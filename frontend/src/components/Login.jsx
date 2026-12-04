import { useState } from "react";
import Icon from "./Icon";

export default function Login({ data, loading, error, onLogin, onRefresh }) {
  const drivers = data?.drivers || [];
  const [agentId, setAgentId] = useState("");
  const chosen = agentId || drivers[0]?.agent_id || "AGT0095";

  return (
    <div className="login">
      <section className="login-hero">
        <div className="blob b1" /><div className="blob b2" /><div className="blob b3" />
        <div className="login-hero-inner">
          <span className="brand-logo big"><Icon name="truck" size={32} strokeWidth={2.2} /></span>
          <h1>Deliver smarter,<br />every single time.</h1>
          <p>See your route, know what to expect, and arrive prepared.</p>
          <div className="float-card fc1"><span className="fc-icon"><Icon name="pin" size={22} /></span><div><strong>Real routes</strong><small>See your road before you ride</small></div></div>
          <div className="float-card fc2"><span className="fc-icon"><Icon name="spark" size={22} /></span><div><strong>Smart check</strong><small>Know if a drop will go well</small></div></div>
        </div>
      </section>

      <section className="login-panel">
        <div className="login-panel-inner">
          <h2>Welcome</h2>
          <p className="muted">Choose how you want to continue.</p>

          {error && (
            <div className="notice error">
              <Icon name="alert" size={18} /> Can't reach the server.
              <button type="button" className="link" onClick={onRefresh}>Try again</button>
            </div>
          )}

          <div className="role-card blue">
            <div className="role-top">
              <span className="role-icon"><Icon name="bike" size={26} /></span>
              <div><h3>I'm a driver</h3><p>My deliveries & route</p></div>
            </div>
            <label className="field">
              <span>My driver ID</span>
              <select value={chosen} onChange={(e) => setAgentId(e.target.value)} disabled={loading && !drivers.length}>
                {drivers.length === 0 && <option value={chosen}>{chosen}</option>}
                {drivers.map((d) => <option key={d.agent_id} value={d.agent_id}>{d.agent_id}</option>)}
              </select>
            </label>
            <button type="button" className="btn btn-primary wide" onClick={() => onLogin("driver", chosen)}>
              Start my day <Icon name="arrow" size={16} />
            </button>
          </div>

          <div className="role-card orange">
            <div className="role-top">
              <span className="role-icon"><Icon name="grid" size={26} /></span>
              <div><h3>I'm in operations</h3><p>Give deliveries to drivers</p></div>
            </div>
            <button type="button" className="btn btn-orange wide" onClick={() => onLogin("operations")}>
              Open dispatch <Icon name="arrow" size={16} />
            </button>
          </div>

          <div className="role-card violet">
            <div className="role-top">
              <span className="role-icon"><Icon name="cpu" size={26} /></span>
              <div><h3>Model performance</h3><p>How well the predictions work</p></div>
            </div>
            <button type="button" className="btn btn-violet wide" onClick={() => onLogin("model")}>
              View the model <Icon name="arrow" size={16} />
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}
