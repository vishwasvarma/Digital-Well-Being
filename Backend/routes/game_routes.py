"""Game identification API endpoints."""

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import game_classifier
from ..database import get_db
from ..models import Game
from ..schemas import GameClassificationResponse, GameClassifyRequest, GameResponse

router = APIRouter(prefix="/api/games", tags=["games"])


def _upsert_game(db: Session, result: dict) -> None:
    executable_name = (result.get("executable_name") or "").strip()
    if not executable_name or result.get("classification") != "Game":
        return
    game_name = result.get("game_name") or executable_name
    existing = db.query(Game).filter(Game.executable_name == executable_name).first()
    now = datetime.now(timezone.utc)
    if existing is None:
        db.add(
            Game(
                game_name=game_name,
                executable_name=executable_name,
                executable_path=result.get("executable_path"),
                detection_source=result.get("detection_source"),
                external_game_id=None,
                classification_status="Game",
                confidence=result.get("confidence"),
                last_verified_time=now,
                created_at=now,
                updated_at=now,
            )
        )
    else:
        existing.game_name = game_name
        existing.executable_path = result.get("executable_path")
        existing.detection_source = result.get("detection_source")
        existing.classification_status = "Game"
        existing.confidence = result.get("confidence")
        existing.last_verified_time = now
    db.commit()


@router.get("", response_model=list[GameResponse])
def list_games(db: Annotated[Session, Depends(get_db)]) -> list[GameResponse]:
    """Return known games stored in the central database."""
    games = db.query(Game).order_by(Game.game_name.asc()).all()
    return [
        GameResponse(
            id=game.id,
            game_name=game.game_name,
            executable_name=game.executable_name,
            executable_path=game.executable_path,
            platform=game.platform,
            detection_source=game.detection_source,
            external_game_id=game.external_game_id,
            classification_status=game.classification_status,
            confidence=game.confidence,
            last_verified_time=game.last_verified_time,
        )
        for game in games
    ]


@router.post("/classify", response_model=list[GameClassificationResponse])
def classify_processes(
    records: list[GameClassifyRequest],
    db: Annotated[Session, Depends(get_db)],
) -> list[GameClassificationResponse]:
    """Classify process executables using the hybrid backend classifier."""
    results: list[GameClassificationResponse] = []
    for record in records:
        process = {
            "process_id": record.process_id,
            "process_name": record.process_name or record.executable_name,
            "executable_name": record.executable_name,
            "executable_path": record.executable_path,
            "parent_pid": None,
            "process_status": "Running",
            "creation_time": None,
            "running_time": None,
            "active_window_title": record.active_window_title,
            "window_handle": None,
            "cpu_usage_percent": record.cpu_usage_percent,
            "memory_usage_mb": record.memory_usage_mb,
        }
        result = game_classifier.classify_process(process)
        results.append(
            GameClassificationResponse(
                process_id=record.process_id,
                process_name=record.process_name or record.executable_name,
                executable_name=result.get("executable_name"),
                executable_path=result.get("executable_path"),
                classification=result.get("classification") or "Unknown",
                game_name=result.get("game_name"),
                detection_source=result.get("detection_source"),
                confidence=result.get("confidence"),
                reason=result.get("reason"),
            )
        )
        _upsert_game(db, result)
    return results