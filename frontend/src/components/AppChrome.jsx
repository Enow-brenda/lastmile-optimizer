import Icon from "./Icon";

export default function AppChrome({ role, subtitle, onLogout, onRefresh, loading, children }) {
  return (
    <div className="shell">
      <header className="topbar">
        <div className="brand">
          <span className="brand-logo"><Icon name="truck" size={22} strokeWidth={2.2} /></span>
          <div>
            <strong>Last<span>Mile</span></strong>
            <small>{role === "driver" ? "Driver app" : role === "model" ? "Model performance" : "Operations"}</small>
          </div>
        </div>
        <div className="topbar-right">
          {subtitle && <span className="who"><i />{subtitle}</span>}
          {onRefresh && (
            <button type="button" className="btn btn-light" onClick={onRefresh} disabled={loading}>
              <Icon name="refresh" size={16} className={loading ? "spin" : ""} /> <span className="hide-sm">Refresh</span>
            </button>
          )}
          <button type="button" className="btn btn-light" onClick={onLogout}>
            <Icon name="logout" size={16} /> <span className="hide-sm">Switch</span>
          </button>
        </div>
      </header>
      <main className="page">{children}</main>
    </div>
  );
}
