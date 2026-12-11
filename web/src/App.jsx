import { Routes, Route, Navigate } from "react-router-dom";
import Landing from "./pages/Landing.jsx";
import Operations from "./pages/Operations.jsx";
import Driver from "./pages/Driver.jsx";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/ops" element={<Operations />} />
      <Route path="/driver/:agentId" element={<Driver />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
