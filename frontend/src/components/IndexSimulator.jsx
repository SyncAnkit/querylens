import React, { useState, useEffect } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  FlaskConical,
  Plus,
  Sparkles,
  TrendingDown,
} from "lucide-react";

export default function IndexSimulator({
  diagnostics = [],
  recommendations = [],
  onSimulate,
  simulating,
  simulationResult,
  simulationError,
}) {
  const [selectedDdls, setSelectedDdls] = useState([]);
  const [customDdl, setCustomDdl] = useState("");

  useEffect(() => {
    setSelectedDdls(recommendations.map((r) => r.ddl));
  }, [recommendations]);

  const toggleDdl = (ddl) => {
    setSelectedDdls((prev) =>
      prev.includes(ddl) ? prev.filter((item) => item !== ddl) : [...prev, ddl]
    );
  };

  const handleAddCustom = (e) => {
    e.preventDefault();
    const trimmed = customDdl.trim();
    if (!trimmed) return;
    if (!selectedDdls.includes(trimmed)) {
      setSelectedDdls((prev) => [...prev, trimmed]);
    }
    setCustomDdl("");
  };

  return (
    <div className="flex flex-col h-full bg-slate-900/80 border-l border-slate-800 p-4 gap-4 overflow-y-auto">
      <div>
        <h2 className="text-sm font-semibold tracking-wide uppercase text-slate-300 flex items-center gap-1.5">
          <FlaskConical className="w-4 h-4 text-emerald-400" />
          Diagnostics & Index Lab
        </h2>
        <p className="text-xs text-slate-400">Zero-cost HypoPG virtual index testing</p>
      </div>

      {/* Bottleneck Diagnostics */}
      <div className="flex flex-col gap-2">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
          Detected Bottlenecks ({diagnostics.length})
        </span>
        {diagnostics.length === 0 ? (
          <div className="rounded-lg bg-slate-950/70 border border-slate-800 p-3 text-xs text-slate-400">
            Run a query profile to inspect sequential scans, sort spills, and row-estimate drift.
          </div>
        ) : (
          diagnostics.map((d, idx) => (
            <div
              key={idx}
              className={`rounded-lg border p-3 text-xs ${
                d.severity === "high"
                  ? "bg-rose-950/30 border-rose-500/40 text-rose-100"
                  : "bg-amber-950/30 border-amber-500/40 text-amber-100"
              }`}
            >
              <div className="font-semibold flex items-center gap-1.5">
                <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                {d.title}
              </div>
              <p className="mt-1 text-[11px] opacity-90 leading-relaxed">{d.detail}</p>
            </div>
          ))
        )}
      </div>

      {/* Candidate Virtual Indexes */}
      <div className="flex flex-col gap-2">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-1">
          <Sparkles className="w-3.5 h-3.5 text-emerald-400" />
          Hypothetical Indexes ({selectedDdls.length} selected)
        </span>

        {recommendations.map((rec) => {
          const checked = selectedDdls.includes(rec.ddl);
          return (
            <label
              key={rec.id}
              className={`cursor-pointer rounded-lg border p-2.5 text-xs transition ${
                checked
                  ? "bg-emerald-950/30 border-emerald-500/50"
                  : "bg-slate-950/70 border-slate-800 opacity-75"
              }`}
            >
              <div className="flex items-start gap-2">
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() => toggleDdl(rec.ddl)}
                  className="mt-1 accent-emerald-500"
                />
                <div className="flex-1 min-w-0">
                  <code className="block font-mono text-[11px] text-emerald-300 break-all">
                    {rec.ddl}
                  </code>
                  <span className="block text-[11px] text-slate-400 mt-1">{rec.reason}</span>
                </div>
              </div>
            </label>
          );
        })}

        {/* Custom DDL Input */}
        <form onSubmit={handleAddCustom} className="flex gap-1.5 mt-1">
          <input
            type="text"
            value={customDdl}
            onChange={(e) => setCustomDdl(e.target.value)}
            placeholder="CREATE INDEX ON orders (customer_id);"
            className="flex-1 rounded-lg bg-slate-950 border border-slate-700 px-2.5 py-1.5 font-mono text-[11px] text-slate-200 focus:outline-none focus:border-emerald-500"
          />
          <button
            type="submit"
            className="px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs"
            title="Add custom CREATE INDEX"
          >
            <Plus className="w-3.5 h-3.5" />
          </button>
        </form>

        <button
          onClick={() => onSimulate(selectedDdls)}
          disabled={simulating || selectedDdls.length === 0}
          className="mt-1 w-full py-2 px-3 rounded-lg bg-sky-500 hover:bg-sky-400 disabled:opacity-40 text-slate-950 font-semibold text-xs transition shadow-lg shadow-sky-500/15"
        >
          {simulating ? "Simulating with HypoPG..." : "Simulate Virtual Indexes"}
        </button>
      </div>

      {simulationError && (
        <div className="rounded-lg bg-rose-950/60 border border-rose-500/40 p-2.5 text-xs text-rose-200">
          {simulationError}
        </div>
      )}

      {/* Before / After Cost Diff */}
      {simulationResult && (
        <div className="rounded-xl bg-slate-950 border border-slate-800 p-3.5 flex flex-col gap-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-200 flex items-center gap-1.5">
              <TrendingDown className="w-4 h-4 text-emerald-400" />
              Planner Cost Impact
            </span>
            <span
              className={`px-2 py-0.5 rounded-full font-mono text-xs font-bold ${
                simulationResult.cost_reduction_pct > 0
                  ? "bg-emerald-500/20 text-emerald-300"
                  : "bg-slate-800 text-slate-400"
              }`}
            >
              {simulationResult.cost_reduction_pct > 0
                ? `-${simulationResult.cost_reduction_pct}% cost`
                : "No change"}
            </span>
          </div>

          <div className="grid grid-cols-2 gap-2 text-xs font-mono">
            <div className="rounded-lg bg-slate-900 p-2 border border-slate-800">
              <span className="text-[10px] text-slate-400 block">Before Cost</span>
              <span className="text-rose-300 font-bold">
                {simulationResult.baseline_total_cost.toLocaleString()}
              </span>
            </div>
            <div className="rounded-lg bg-slate-900 p-2 border border-slate-800">
              <span className="text-[10px] text-slate-400 block">After HypoPG</span>
              <span className="text-emerald-300 font-bold">
                {simulationResult.simulated_total_cost.toLocaleString()}
              </span>
            </div>
          </div>

          <div className="text-[11px] flex items-center gap-1.5">
            {simulationResult.index_adopted ? (
              <span className="text-emerald-300 flex items-center gap-1">
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
                Optimizer switched to Index Scan!
              </span>
            ) : (
              <span className="text-amber-300">
                Planner kept existing scan (try a composite column order).
              </span>
            )}
          </div>

          {/* Scan Strategy Comparison */}
          <div className="text-[11px] border-t border-slate-800 pt-2 space-y-1">
            <div className="text-slate-400 font-semibold">Simulated Access Paths:</div>
            {simulationResult.simulated_scans.map((s, i) => (
              <div key={i} className="font-mono text-slate-300 flex justify-between">
                <span>{s.node_type}</span>
                <span className="text-sky-400 truncate max-w-[140px]">{s.relation}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
