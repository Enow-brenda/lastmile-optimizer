export default function PredictResult({ result }) {
  if (!result) return null;
  const p = Number(result.p_fail || 0);
  const pct = p * 100;
  const riskLabel = pct < 0.1 ? "<0.1%" : pct < 1 ? pct.toFixed(2) + "%" : pct.toFixed(1) + "%";
  const bad = result.decision === "prevent" || result.prevent_recommended;
  const raw = result.p_fail_raw != null ? (Number(result.p_fail_raw) * 100) : null;
  const modelP = result.p_fail_model != null ? (Number(result.p_fail_model) * 100) : null;
  const heurP = result.p_fail_heuristic != null ? (Number(result.p_fail_heuristic) * 100) : null;
  return (
    <div className={`rounded-2xl border p-4 ${bad ? "border-amber-200 bg-amber-50/80" : "border-emerald-200 bg-emerald-50/80"}`}>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">Failure risk score</div>
          <div className={`mt-1 text-3xl font-extrabold ${bad ? "text-amber-700" : "text-emerald-700"}`}>{riskLabel}</div>
          <div className="mt-1 text-[11px] text-slate-500">
            {result.score_mode === "blended_demo_v1" ? "Blended score: ML model + operational signals (demo-calibrated)."
              : result.score_mode === "heuristic_v1" ? "Heuristic score: operational signals only (demo)."
              : "Model score (calibrated)."}
          </div>
        </div>
        <div className={`rounded-full px-3 py-1.5 text-sm font-semibold ${bad ? "bg-amber-200 text-amber-900" : "bg-emerald-200 text-emerald-900"}`}>
          {bad ? "Prevent / High risk" : "Deliver / Low risk"}
        </div>
      </div>

      <div className="mt-4 grid grid-cols-2 gap-2 text-xs text-slate-700 sm:grid-cols-4">
        <div className="rounded-xl bg-white/70 p-2.5 ring-1 ring-black/5"><span className="text-slate-500">Decision</span><div className="font-semibold">{result.decision}</div></div>
        <div className="rounded-xl bg-white/70 p-2.5 ring-1 ring-black/5"><span className="text-slate-500">Threshold</span><div className="font-semibold">{result.tau}</div></div>
        <div className="rounded-xl bg-white/70 p-2.5 ring-1 ring-black/5"><span className="text-slate-500">Expected fail cost</span><div className="font-semibold">${result.expected_fail_cost}</div></div>
        <div className="rounded-xl bg-white/70 p-2.5 ring-1 ring-black/5"><span className="text-slate-500">Mode</span><div className="font-semibold">{result.score_mode || "model"}</div></div>
      </div>

      {(modelP != null || heurP != null || raw != null) && (
        <div className="mt-3 grid grid-cols-2 gap-2 text-[11px] text-slate-600 sm:grid-cols-3">
          {modelP != null && <div className="rounded-lg bg-white/60 px-2.5 py-2 ring-1 ring-black/5"><span className="text-slate-400">Model (calibrated)</span><div className="font-medium text-slate-700">{modelP < 0.01 ? modelP.toExponential(2) : modelP.toFixed(2)}%</div></div>}
          {heurP != null && <div className="rounded-lg bg-white/60 px-2.5 py-2 ring-1 ring-black/5"><span className="text-slate-400">Operational signals</span><div className="font-medium text-slate-700">{heurP.toFixed(2)}%</div></div>}
          {raw != null && <div className="rounded-lg bg-white/60 px-2.5 py-2 ring-1 ring-black/5"><span className="text-slate-400">Raw model prob</span><div className="font-medium text-slate-700">{raw < 0.01 ? raw.toExponential(2) : raw.toFixed(3)}%</div></div>}
        </div>
      )}

      <p className="mt-3 text-xs text-slate-600">
        {bad
          ? "Recommended action: confirm address / contact recipient / consider reschedule before attempt."
          : "Recommended action: proceed with delivery; monitor normal precautions."}
      </p>
    </div>
  );
}
