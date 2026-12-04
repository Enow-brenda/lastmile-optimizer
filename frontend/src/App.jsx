import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import DriverDashboard from "./components/DriverDashboard";
import Login from "./components/Login";
import ModelDashboard from "./components/ModelDashboard";
import OperationsDashboard from "./components/OperationsDashboard";
import "./index.css";

const SESSION_KEY = "lastmile.demo.session.v2";

function readSession() {
  try {
    const raw = localStorage.getItem(SESSION_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (parsed?.role === "operations") return { role: "operations" };
    if (parsed?.role === "model") return { role: "model" };
    if (parsed?.role === "driver" && parsed.agentId) {
      return { role: "driver", agentId: parsed.agentId };
    }
  } catch {
    return null;
  }
  return null;
}

export default function App() {
  const [session, setSession] = useState(readSession);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const overview = await api.overview();
      setData(overview);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const login = (role, agentId = null) => {
    const next = role === "driver" ? { role, agentId } : { role };
    localStorage.setItem(SESSION_KEY, JSON.stringify(next));
    setSession(next);
  };

  const logout = () => {
    localStorage.removeItem(SESSION_KEY);
    setSession(null);
    refresh();
  };

  if (!session) {
    return (
      <Login
        data={data}
        loading={loading}
        error={error}
        onLogin={login}
        onRefresh={refresh}
      />
    );
  }

  if (session.role === "model") {
    return (
      <ModelDashboard
        data={data}
        loading={loading}
        error={error}
        refresh={refresh}
        onLogout={logout}
      />
    );
  }

  if (session.role === "operations") {
    return (
      <OperationsDashboard
        data={data}
        loading={loading}
        error={error}
        refresh={refresh}
        onLogout={logout}
      />
    );
  }

  return (
    <DriverDashboard
      data={data}
      agentId={session.agentId}
      loading={loading}
      error={error}
      refresh={refresh}
      onLogout={logout}
    />
  );
}
