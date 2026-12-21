"""PySide6 desktop interface for the Digital Well-Being monitor (Phase 9)."""

from __future__ import annotations

import sys
from datetime import datetime, timezone

from PySide6.QtCore import Qt, QThread, QTimer
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDateEdit,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtCore import QDate

from .settings_store import load_settings, save_settings
from .worker import MonitorWorker
from . import health as health_store


def _fmt_duration(seconds):
    seconds = int(max(0, float(seconds or 0)))
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:02d}"


def _fmt_ts(value):
    if not value:
        return "-"
    try:
        dt = datetime.fromisoformat(str(value))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone().strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return str(value)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Digital Well-Being Monitor")
        self.resize(1120, 760)
        self.settings = load_settings()
        self._thread: QThread | None = None
        self._worker: MonitorWorker | None = None
        self._build_ui()
        self._load_settings_to_form()
        self._refresh_status_labels_idle()

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)

        header = QHBoxLayout()
        title = QLabel("Digital Well-Being Monitor")
        title.setStyleSheet("font-size: 22px; font-weight: 600;")
        subtitle = QLabel("Local monitoring runs in background. Web dashboard is optional.")
        subtitle.setStyleSheet("color: #555;")
        title_box = QVBoxLayout()
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch(1)
        self.start_btn = QPushButton("Start Monitoring")
        self.stop_btn = QPushButton("Stop Monitoring")
        self.stop_btn.setEnabled(False)
        self.start_btn.clicked.connect(self.start_monitoring)
        self.stop_btn.clicked.connect(self.stop_monitoring)
        header.addWidget(self.start_btn)
        header.addWidget(self.stop_btn)
        layout.addLayout(header)

        status_grid = QGridLayout()
        layout.addLayout(status_grid)
        self.monitor_status_label = QLabel("Stopped")
        self.backend_status_label = QLabel("Unknown")
        self.phys_status_label = QLabel("Unknown")
        self.last_update_label = QLabel("-")
        self._add_status_card(status_grid, 0, "Monitor", self.monitor_status_label)
        self._add_status_card(status_grid, 1, "Backend API", self.backend_status_label)
        self._add_status_card(status_grid, 2, "Physiological Data", self.phys_status_label)
        self._add_status_card(status_grid, 3, "Last Update", self.last_update_label)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)

        monitor_tab = QWidget()
        monitor_layout = QHBoxLayout(monitor_tab)
        self.tabs.addTab(monitor_tab, "Monitoring")

        left = QVBoxLayout()
        right = QVBoxLayout()
        monitor_layout.addLayout(left, 3)
        monitor_layout.addLayout(right, 2)

        # Current session / daily summary
        summary_box = QGroupBox("Current Session & Daily Summary")
        summary_form = QFormLayout(summary_box)
        self.current_game_label = QLabel("None")
        self.current_session_start_label = QLabel("-")
        self.current_session_duration_label = QLabel("-")
        self.active_count_label = QLabel("0")
        self.today_total_label = QLabel("00:00:00")
        self.today_sessions_label = QLabel("0")
        summary_form.addRow("Current game:", self.current_game_label)
        summary_form.addRow("Session start:", self.current_session_start_label)
        summary_form.addRow("Session duration:", self.current_session_duration_label)
        summary_form.addRow("Active game sessions:", self.active_count_label)
        summary_form.addRow("Today's gaming total:", self.today_total_label)
        summary_form.addRow("Today's sessions:", self.today_sessions_label)
        left.addWidget(summary_box)

        # Active sessions table
        active_box = QGroupBox("Active Game Sessions")
        active_layout = QVBoxLayout(active_box)
        self.active_table = QTableWidget(0, 4)
        self.active_table.setHorizontalHeaderLabels(["Game", "Started", "Duration", "Source"])
        self.active_table.horizontalHeader().setStretchLastSection(True)
        self.active_table.verticalHeader().setVisible(False)
        self.active_table.setEditTriggers(QTableWidget.NoEditTriggers)
        active_layout.addWidget(self.active_table)
        left.addWidget(active_box, 1)

        # Recent history
        history_box = QGroupBox("Recent Gaming Sessions")
        history_layout = QVBoxLayout(history_box)
        self.history_table = QTableWidget(0, 4)
        self.history_table.setHorizontalHeaderLabels(["Game", "Status", "Duration", "Start"])
        self.history_table.horizontalHeader().setStretchLastSection(True)
        self.history_table.verticalHeader().setVisible(False)
        self.history_table.setEditTriggers(QTableWidget.NoEditTriggers)
        history_layout.addWidget(self.history_table)
        left.addWidget(history_box, 1)

        # Settings
        settings_box = QGroupBox("Settings")
        form = QFormLayout(settings_box)
        self.daily_limit_spin = QSpinBox(); self.daily_limit_spin.setRange(0, 24*60); self.daily_limit_spin.setSuffix(" min")
        self.break_spin = QSpinBox(); self.break_spin.setRange(1, 24*60); self.break_spin.setSuffix(" min")
        self.interval_spin = QSpinBox(); self.interval_spin.setRange(2, 300); self.interval_spin.setSuffix(" sec")
        self.retention_spin = QSpinBox(); self.retention_spin.setRange(1, 3650); self.retention_spin.setSuffix(" days")
        self.backend_url_edit = QLineEdit()
        self.break_enabled_cb = QCheckBox("Enable break reminders")
        self.notifications_cb = QCheckBox("Enable gaming-time alerts / reminders")
        self.high_stress_cb = QCheckBox("Enable high stress alert flag (requires physiology/stress data)")
        self.monitor_games_cb = QCheckBox("Monitor game sessions")
        self.monitor_processes_cb = QCheckBox("Monitor process/resource samples")
        self.collect_physiology_cb = QCheckBox("Collect/expect physiological data")
        self.sync_backend_cb = QCheckBox("Sync process samples to backend API")
        form.addRow("Daily gaming limit:", self.daily_limit_spin)
        form.addRow("Break reminder interval:", self.break_spin)
        form.addRow("Monitoring interval:", self.interval_spin)
        form.addRow("Backend URL:", self.backend_url_edit)
        form.addRow("Data retention:", self.retention_spin)
        form.addRow("", self.monitor_games_cb)
        form.addRow("", self.monitor_processes_cb)
        form.addRow("", self.sync_backend_cb)
        form.addRow("", self.collect_physiology_cb)
        form.addRow("", self.break_enabled_cb)
        form.addRow("", self.notifications_cb)
        form.addRow("", self.high_stress_cb)
        btn_row = QHBoxLayout()
        self.save_btn = QPushButton("Save Settings")
        self.save_btn.clicked.connect(self.save_settings_from_form)
        btn_row.addWidget(self.save_btn)
        btn_row.addStretch(1)
        form.addRow("", btn_row)
        right.addWidget(settings_box)

        # Alerts / log
        alerts_box = QGroupBox("Alerts & Activity Log")
        alerts_layout = QVBoxLayout(alerts_box)
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        alerts_layout.addWidget(self.log_text)
        right.addWidget(alerts_box, 1)

        self._build_health_tab()

        self.statusBar().showMessage("Ready")

        # refresh current session duration while running
        self._ui_timer = QTimer(self)
        self._ui_timer.timeout.connect(self._tick_current_duration)
        self._ui_timer.start(1000)
        self._current_session_start = None
        self.refresh_health_data()

    def _add_status_card(self, grid, col, title, value_label):
        box = QGroupBox(title)
        v = QVBoxLayout(box)
        value_label.setWordWrap(True)
        value_label.setStyleSheet("font-weight: 600;")
        v.addWidget(value_label)
        grid.addWidget(box, 0, col)

    def _load_settings_to_form(self):
        s = self.settings
        self.daily_limit_spin.setValue(int(s.get("daily_gaming_limit_minutes", 120)))
        self.break_spin.setValue(int(s.get("break_reminder_minutes", 60)))
        self.interval_spin.setValue(int(s.get("monitor_interval_seconds", 10)))
        self.retention_spin.setValue(int(s.get("data_retention_days", 30)))
        self.backend_url_edit.setText(str(s.get("backend_url", "http://127.0.0.1:8000")))
        self.break_enabled_cb.setChecked(bool(s.get("break_reminder_enabled", True)))
        self.notifications_cb.setChecked(bool(s.get("notifications_enabled", True)))
        self.high_stress_cb.setChecked(bool(s.get("high_stress_alerts", False)))
        self.monitor_games_cb.setChecked(bool(s.get("monitor_games", True)))
        self.monitor_processes_cb.setChecked(bool(s.get("monitor_processes", True)))
        self.collect_physiology_cb.setChecked(bool(s.get("collect_physiology", True)))
        self.sync_backend_cb.setChecked(bool(s.get("sync_to_backend", True)))

    def _collect_settings_from_form(self):
        return {
            "daily_gaming_limit_minutes": int(self.daily_limit_spin.value()),
            "break_reminder_minutes": int(self.break_spin.value()),
            "monitor_interval_seconds": int(self.interval_spin.value()),
            "backend_url": self.backend_url_edit.text().strip(),
            "data_retention_days": int(self.retention_spin.value()),
            "break_reminder_enabled": self.break_enabled_cb.isChecked(),
            "notifications_enabled": self.notifications_cb.isChecked(),
            "high_stress_alerts": self.high_stress_cb.isChecked(),
            "monitor_games": self.monitor_games_cb.isChecked(),
            "monitor_processes": self.monitor_processes_cb.isChecked(),
            "collect_physiology": self.collect_physiology_cb.isChecked(),
            "sync_to_backend": self.sync_backend_cb.isChecked(),
        }

    def save_settings_from_form(self):
        self.settings = save_settings(self._collect_settings_from_form())
        if self._worker:
            self._worker.update_settings(self.settings)
        self._log("Settings saved.")
        self.statusBar().showMessage("Settings saved", 4000)

    def _refresh_status_labels_idle(self):
        self.monitor_status_label.setText("Stopped")
        self.backend_status_label.setText("Not checked")
        self.phys_status_label.setText("Not checked")

    def _log(self, message):
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_text.append(f"[{ts}] {message}")

    def start_monitoring(self):
        if self._thread is not None:
            return
        self.settings = save_settings(self._collect_settings_from_form())
        self._thread = QThread(self)
        self._worker = MonitorWorker(self.settings)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.status.connect(self._on_status)
        self._worker.snapshot.connect(self._on_snapshot)
        self._worker.alert.connect(self._on_alert)
        self._worker.error.connect(self._on_error)
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.finished.connect(self._on_thread_finished)
        self._thread.start()
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.monitor_status_label.setText("Running")
        self._log("Monitoring started.")

    def stop_monitoring(self):
        if self._worker:
            self._worker.stop()
        self.stop_btn.setEnabled(False)
        self.statusBar().showMessage("Stopping monitoring...")

    def _on_thread_finished(self):
        self._thread = None
        self._worker = None
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.monitor_status_label.setText("Stopped")
        self.statusBar().showMessage("Monitoring stopped", 4000)

    def _on_status(self, message):
        self.statusBar().showMessage(message)
        if message.lower().startswith("monitoring stopped") or message.lower().startswith("stopped"):
            self.monitor_status_label.setText("Stopped")
        else:
            self.monitor_status_label.setText("Running")

    def _on_error(self, message):
        self._log(f"Error: {message.splitlines()[-1] if message else 'unknown'}")

    def _on_alert(self, alert):
        title = alert.get("title", "Alert")
        msg = alert.get("message", "")
        self._log(f"ALERT: {title} - {msg}")
        if self.settings.get("notifications_enabled", True):
            QMessageBox.information(self, title, msg)

    def _on_snapshot(self, snap):
        backend = snap.get("backend_status") or {}
        phys = snap.get("physiology_status") or {}
        self.backend_status_label.setText("Connected" if backend.get("connected") else "Disconnected")
        self.backend_status_label.setToolTip(str(backend.get("detail") or ""))
        if self.settings.get("collect_physiology", True):
            self.phys_status_label.setText("Available" if phys.get("connected") else "No recent data")
        else:
            self.phys_status_label.setText("Disabled")
        self.phys_status_label.setToolTip(str(phys.get("detail") or ""))
        self.last_update_label.setText(_fmt_ts(snap.get("timestamp")))

        summary = snap.get("daily_summary") or {}
        self.today_total_label.setText(_fmt_duration(summary.get("total_seconds")))
        self.today_sessions_label.setText(str(summary.get("session_count", 0)))
        active = snap.get("active_sessions") or []
        self.active_count_label.setText(str(len(active)))

        if active:
            current = active[0]
            self.current_game_label.setText(str(current.get("game_name") or "Unknown"))
            self.current_session_start_label.setText(_fmt_ts(current.get("start_time")))
            self._current_session_start = current.get("start_time")
            self._tick_current_duration()
        else:
            self.current_game_label.setText("None")
            self.current_session_start_label.setText("-")
            self.current_session_duration_label.setText("-")
            self._current_session_start = None

        self._fill_active_table(active)
        self._fill_history_table(snap.get("recent_sessions") or [])

        if snap.get("sync_error"):
            self._log(f"Backend sync warning: {snap['sync_error']}")

    def _fill_active_table(self, rows):
        self.active_table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            self.active_table.setItem(i, 0, QTableWidgetItem(str(row.get("game_name") or "-")))
            self.active_table.setItem(i, 1, QTableWidgetItem(_fmt_ts(row.get("start_time"))))
            dur = "-"
            start = row.get("start_time")
            if start:
                try:
                    st = datetime.fromisoformat(str(start))
                    if st.tzinfo is None:
                        st = st.replace(tzinfo=timezone.utc)
                    dur = _fmt_duration((datetime.now(timezone.utc) - st).total_seconds())
                except Exception:
                    pass
            self.active_table.setItem(i, 2, QTableWidgetItem(dur))
            self.active_table.setItem(i, 3, QTableWidgetItem(str(row.get("detection_source") or "-")))

    def _fill_history_table(self, rows):
        self.history_table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            self.history_table.setItem(i, 0, QTableWidgetItem(str(row.get("game_name") or "-")))
            self.history_table.setItem(i, 1, QTableWidgetItem(str(row.get("session_status") or "-")))
            self.history_table.setItem(i, 2, QTableWidgetItem(_fmt_duration(row.get("duration_seconds"))))
            self.history_table.setItem(i, 3, QTableWidgetItem(_fmt_ts(row.get("start_time"))))

    def _tick_current_duration(self):
        if not self._current_session_start:
            return
        try:
            st = datetime.fromisoformat(str(self._current_session_start))
            if st.tzinfo is None:
                st = st.replace(tzinfo=timezone.utc)
            self.current_session_duration_label.setText(_fmt_duration((datetime.now(timezone.utc) - st).total_seconds()))
        except Exception:
            pass

    def _build_health_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        self.tabs.addTab(tab, "Health & Lifestyle")

        cards = QGridLayout()
        layout.addLayout(cards)
        self.sleep_value_label = QLabel("-")
        self.steps_value_label = QLabel("-")
        self.water_value_label = QLabel("-")
        self.water_note_label = QLabel("-")
        self.gaming_value_label = QLabel("-")
        self._add_status_card(cards, 0, "Sleep (Today)", self.sleep_value_label)
        self._add_status_card(cards, 1, "Steps (Today)", self.steps_value_label)
        water_box = QGroupBox("Water Intake (Today)")
        wv = QVBoxLayout(water_box)
        self.water_value_label.setStyleSheet("font-weight: 600;")
        self.water_note_label.setWordWrap(True)
        self.water_note_label.setStyleSheet("color: #555;")
        wv.addWidget(self.water_value_label)
        wv.addWidget(self.water_note_label)
        cards.addWidget(water_box, 0, 2)
        self._add_status_card(cards, 3, "Gaming (Today)", self.gaming_value_label)

        body = QHBoxLayout()
        layout.addLayout(body, 1)

        left = QVBoxLayout(); right = QVBoxLayout()
        body.addLayout(left, 2); body.addLayout(right, 2)

        entry_box = QGroupBox("Manual Data Entry")
        form = QFormLayout(entry_box)
        self.sleep_date_edit = QDateEdit(QDate.currentDate()); self.sleep_date_edit.setCalendarPopup(True)
        self.sleep_minutes_spin = QSpinBox(); self.sleep_minutes_spin.setRange(0, 1440); self.sleep_minutes_spin.setSuffix(" min"); self.sleep_minutes_spin.setValue(480)
        self.steps_date_edit = QDateEdit(QDate.currentDate()); self.steps_date_edit.setCalendarPopup(True)
        self.steps_spin = QSpinBox(); self.steps_spin.setRange(0, 300000); self.steps_spin.setValue(5000); self.steps_spin.setSuffix(" steps")
        self.water_date_edit = QDateEdit(QDate.currentDate()); self.water_date_edit.setCalendarPopup(True)
        self.water_spin = QSpinBox(); self.water_spin.setRange(0, 20000); self.water_spin.setValue(250); self.water_spin.setSuffix(" ml")
        form.addRow("Sleep date:", self.sleep_date_edit)
        form.addRow("Sleep duration:", self.sleep_minutes_spin)
        sleep_btn = QPushButton("Save Sleep"); sleep_btn.clicked.connect(self.save_sleep_entry); form.addRow("", sleep_btn)
        form.addRow("Steps date:", self.steps_date_edit)
        form.addRow("Steps:", self.steps_spin)
        steps_btn = QPushButton("Save Steps"); steps_btn.clicked.connect(self.save_steps_entry); form.addRow("", steps_btn)
        form.addRow("Water date:", self.water_date_edit)
        form.addRow("Water intake:", self.water_spin)
        water_btn = QPushButton("Save Water"); water_btn.clicked.connect(self.save_water_entry); form.addRow("", water_btn)
        refresh_btn = QPushButton("Refresh Health Data"); refresh_btn.clicked.connect(self.refresh_health_data)
        form.addRow("", refresh_btn)
        left.addWidget(entry_box)

        note = QLabel("Water estimate is shown only when no actual record exists for the selected day. Estimates are not saved as actual intake.")
        note.setWordWrap(True); note.setStyleSheet("color: #555;")
        left.addWidget(note)
        left.addStretch(1)

        recent_box = QGroupBox("Recent Health Records")
        rv = QVBoxLayout(recent_box)
        self.health_table = QTableWidget(0, 4)
        self.health_table.setHorizontalHeaderLabels(["Type", "Date", "Value", "Source / Note"])
        self.health_table.horizontalHeader().setStretchLastSection(True)
        self.health_table.verticalHeader().setVisible(False)
        self.health_table.setEditTriggers(QTableWidget.NoEditTriggers)
        rv.addWidget(self.health_table)
        right.addWidget(recent_box, 1)

        trend_box = QGroupBox("7-Day Averages")
        tf = QFormLayout(trend_box)
        self.avg_sleep_label = QLabel("-")
        self.avg_steps_label = QLabel("-")
        self.avg_water_label = QLabel("-")
        tf.addRow("Avg sleep:", self.avg_sleep_label)
        tf.addRow("Avg steps:", self.avg_steps_label)
        tf.addRow("Avg water:", self.avg_water_label)
        right.addWidget(trend_box)

    def refresh_health_data(self):
        try:
            overview = health_store.load_overview()
            trends = health_store.load_trends(days=7)
            recent = health_store.load_recent()
        except Exception as exc:
            self._log(f"Health data error: {exc}")
            return
        sleep = overview.get("sleep") or {}
        steps = overview.get("steps") or {}
        water = overview.get("water") or {}
        gaming = overview.get("gaming") or {}
        self.sleep_value_label.setText(health_store.fmt_sleep_minutes(sleep.get("total_sleep_minutes")) if sleep else "-")
        self.sleep_value_label.setToolTip(f"Source: {sleep.get('source', '-')}" if sleep else "No data")
        self.steps_value_label.setText(str(steps.get("total_steps")) if steps.get("total_steps") is not None else "-")
        self.steps_value_label.setToolTip(f"Source: {steps.get('source', '-')}" if steps else "No data")
        if water.get("water_amount_ml") is None:
            self.water_value_label.setText("No data")
            self.water_note_label.setText(water.get("message") or "Enter a manual water record.")
        else:
            suffix = " (Estimated)" if water.get("is_estimated") else ""
            self.water_value_label.setText(f"{water.get('water_amount_ml')} ml{suffix}")
            if water.get("is_estimated"):
                self.water_note_label.setText(water.get("message") or "Based on previous recorded intake")
            else:
                self.water_note_label.setText(f"Source: {water.get('source', 'manual')}")
        self.gaming_value_label.setText(_fmt_duration(gaming.get("today_gaming_seconds", 0)))

        self.avg_sleep_label.setText(health_store.fmt_sleep_minutes((trends.get("sleep") or {}).get("average_sleep_minutes")))
        avg_steps = (trends.get("steps") or {}).get("average_daily_steps")
        self.avg_steps_label.setText(str(int(round(avg_steps))) if avg_steps is not None else "-")
        avg_water = (trends.get("water") or {}).get("average_daily_water_ml")
        self.avg_water_label.setText(f"{int(round(avg_water))} ml" if avg_water is not None else "-")

        rows = []
        for r in recent.get("sleep", []):
            rows.append(("Sleep", r.get("sleep_date"), health_store.fmt_sleep_minutes(r.get("total_sleep_minutes")), r.get("source", "-")))
        for r in recent.get("steps", []):
            rows.append(("Steps", r.get("record_date"), str(r.get("total_steps")), r.get("source", "-")))
        for r in recent.get("water", []):
            val = f"{r.get('water_amount_ml')} ml" + (" (estimated)" if r.get("is_estimated") else "")
            rows.append(("Water", r.get("record_date"), val, r.get("source", "-")))
        rows.sort(key=lambda x: str(x[1]), reverse=True)
        self.health_table.setRowCount(min(len(rows), 20))
        for i, row in enumerate(rows[:20]):
            for col, val in enumerate(row):
                self.health_table.setItem(i, col, QTableWidgetItem(str(val)))

    def save_sleep_entry(self):
        try:
            health_store.save_sleep(self.sleep_date_edit.date().toString("yyyy-MM-dd"), int(self.sleep_minutes_spin.value()))
            self._log("Sleep record saved.")
            self.refresh_health_data()
        except Exception as exc:
            QMessageBox.warning(self, "Sleep", str(exc))

    def save_steps_entry(self):
        try:
            health_store.save_steps(self.steps_date_edit.date().toString("yyyy-MM-dd"), int(self.steps_spin.value()))
            self._log("Steps record saved.")
            self.refresh_health_data()
        except Exception as exc:
            QMessageBox.warning(self, "Steps", str(exc))

    def save_water_entry(self):
        try:
            health_store.save_water(self.water_date_edit.date().toString("yyyy-MM-dd"), int(self.water_spin.value()))
            self._log("Water record saved.")
            self.refresh_health_data()
        except Exception as exc:
            QMessageBox.warning(self, "Water", str(exc))

    def closeEvent(self, event):
        if self._thread is not None and self._worker is not None:
            reply = QMessageBox.question(self, "Quit", "Monitoring is running. Stop monitoring and exit?", QMessageBox.Yes | QMessageBox.No)
            if reply != QMessageBox.Yes:
                event.ignore()
                return
            self._worker.stop()
            self._thread.quit()
            self._thread.wait(5000)
        event.accept()


def main(argv=None):
    app = QApplication(sys.argv if argv is None else [sys.argv[0], *argv])
    app.setApplicationName("Digital Well-Being")
    window = MainWindow()
    window.show()
    return app.exec()

