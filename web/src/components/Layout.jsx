import { Link, useLocation } from "react-router-dom";

export default function Layout({ children, title, subtitle, right }) {
  const loc = useLocation();
  const nav = [
    { to: "/", label: "Home" },
    { to: "/ops", label: "Operations" },
  ];
  return (
    <div className="min-h-screen bg-[#f3f8f7] text-ink relative overflow-x-hidden">
      <div className="pointer-events-none absolute inset-0 bg-grid opacity-60" />
      <div className="pointer-events-none absolute -top-24 -left-24 h-72 w-72 rounded-full bg-brand-200/40 blur-3xl" />
      <div className="pointer-events-none absolute top-32 right-0 h-80 w-80 rounded-full bg-emerald-100/60 blur-3xl" />

      <header className="sticky top-0 z-40 border-b border-white/60 bg-white/70 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-3.5">
          <Link to="/" className="group flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-brand-500 to-brand-700 text-sm font-extrabold text-white shadow-md shadow-brand-600/20 transition-transform duration-200 group-hover:scale-105">LM</div>
            <div>
              <div className="text-lg font-extrabold leading-tight tracking-tight text-brand-900">LastMile Optimizer</div>
              <div className="text-[11px] font-medium text-slate-500">Failure-risk scoring & delivery operations</div>
            </div>
          </Link>
          <div className="flex items-center gap-1 rounded-xl bg-slate-100/80 p-1 text-sm">
            {nav.map((n) => {
              const active = loc.pathname === n.to;
              return (
                <Link key={n.to} to={n.to}
                  className={`rounded-lg px-4 py-2 font-medium transition-all duration-200 ${active ? "bg-white text-brand-700 shadow-sm" : "text-slate-600 hover:text-slate-900"}`}>
                  {n.label}
                </Link>
              );
            })}
          </div>
        </div>
      </header>

      <main className="relative mx-auto max-w-7xl px-5 py-7">
        {(title || right) && (
          <div className="mb-6 flex flex-wrap items-end justify-between gap-4 animate-fade-up">
            <div>
              {title && <h1 className="text-3xl font-extrabold tracking-tight text-slate-900">{title}</h1>}
              {subtitle && <p className="mt-1.5 max-w-3xl text-sm text-slate-600">{subtitle}</p>}
            </div>
            {right}
          </div>
        )}
        <div className="animate-fade-up delay-1">{children}</div>
      </main>
    </div>
  );
}
