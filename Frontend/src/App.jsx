import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./layouts/Layout";
import Overview from "./pages/Overview";
import GamingHistory from "./pages/GamingHistory";
import GameAnalytics from "./pages/GameAnalytics";
import ResourceMonitoring from "./pages/ResourceMonitoring";
import WellBeing from "./pages/WellBeing";
import HealthLifestyle from "./pages/HealthLifestyle";
import Reports from "./pages/Reports";
import Settings from "./pages/Settings";

export default function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Overview />} />
        <Route path="/history" element={<GamingHistory />} />
        <Route path="/analytics" element={<GameAnalytics />} />
        <Route path="/resources" element={<ResourceMonitoring />} />
        <Route path="/wellbeing" element={<WellBeing />} />
        <Route path="/health" element={<HealthLifestyle />} />
        <Route path="/reports" element={<Reports />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Layout>
  );
}
