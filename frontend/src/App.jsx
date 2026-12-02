import React, { useEffect, useState } from "react";
import "./index.css";

function App() {
  const [role, setRole] = useState(null);

  useEffect(() => {
    const stored = localStorage.getItem("demoRole");
    if (stored) setRole(stored);
  }, []);

  const handleLogin = (r) => {
    localStorage.setItem("demoRole", r);
    setRole(r);
  };

  if (!role) return <Login onLogin={handleLogin} />;

  if (role === "driver") return <DriverDashboard />;
  if (role === "operations") return <OperationsDashboard />;

  return null;
}

// ---------- Login component ----------
function Login({ onLogin }) {
  return (
    <div style={{ padding: "2rem", textAlign: "center" }}>
      <h2>LastMile Optimiser Demo</h2>
      <button
        className="driver"
        style={{ width: "100%", padding: "12px", margin: "10px 0", background: "#FFC107", color: "#212529" },
        onClick={() => onLogin("driver")}
      >
        Demo as Driver
      </button>
      <button
        className="ops"
        style={{ width: "100%", padding: "12px", margin: "10px 0", background: "#FF9900", color: "#fff" },
        onClick={() => onLogin("operations")}
      >
        Demo as Operations
      </button>
    </div>
  );
}

// ---------- Driver Dashboard component ----------
function DriverDashboard() {
  return (
    <div style={{ padding: "2rem", textAlign: "center" }}>
      <h1>Driver Dashboard</h1>
      <p>Welcome, driver!</p>
      <p>Overall primary failure rate: <strong>0.1777</strong> (≈ 17 %).</p>
      <p>Hotspot zones: <strong>40</strong> (22 High, 18 Critical).</p>
      <button
        style={{
          marginTop: "1em",
          width: "100%",
          padding: "12px",
          background: "#dc3545",
          color: "#fff"
        },
        onClick={() => {
          localStorage.removeItem("demoRole");
          window.location.reload();
        }}
      >
        Logout
      </button>
    </div>
  );
}

// ---------- Operations Dashboard component ----------
function OperationsDashboard() {
  return (
    <div style={{ padding: "2rem", textAlign: "center" }}>
      <h1>Operations Dashboard</h1>
      <div style={{ margin: "1rem 0" }}>
        <p>Active hotspots: <strong>40</strong></p>
        <p>Critical hotspots: <strong>18</strong></p>
        <p>High hotspots: <strong>22</strong></p>
        <p>Overall primary failure rate: <strong>0.1777</strong> (≈ 17 %).</p>
      </div>
      <button
        style={{ marginTop: "1em", width: "100%", padding: "12px", background: "#dc3545", color: "#fff" }}
        onClick={() => { localStorage.removeItem("demoRole"); window.location.reload(); }}
      >
        Logout
      </button>
    </div>
  );
}