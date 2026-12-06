import React from "react";
import { Play, Sparkles, Clock, Cpu, AlertCircle } from "lucide-react";

export default function QueryEditor({
  sql,
  onSqlChange,
  presets,
  selectedPreset,
  onSelectPreset,
  onRunProfile,
  loading,
  error,
  planSummary,
}) {
  const handleKeyDown = (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
      e.preventDefault();
      onRunProfile();
    }
  };

  return (
    <div className="flex flex-col h-full bg-slate-900/80 border-r border-slate-800 p-4 gap-4">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold tracking-wide uppercase text-slate-300">
            SQL Workbench
          </h2>
          <p className="text-xs text-slate-400">Read-only EXPLAIN ANALYZE sandbox</p>
        </div>
        <button
          onClick={onRunProfile}
          disabled={loading || !sql.trim()}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-slate-950 font-semibold text-xs transition shadow-lg shadow-emerald-500/20"
        >
          <Play className="w-3.5 h-3.5 fill-current" />
          {loading ? "Profiling..." : "Profile Query"}
        </button>
      </div>

      {/* Preset Selector */}
      <div className="flex flex-col gap-1.5">
        <label className="text-xs font-medium text-slate-400 flex items-center gap-1">
          <Sparkles className="w-3.5 h-3.5 text-amber-400" />
          Benchmark Scenarios
        </label>
        <select
          value={selectedPreset}
          onChange={(e) => onSelectPreset(e.target.value)}
          className="w-full rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-emerald-500"
        >
          {presets.map((p) => (
            <option key={p.id} value={p.id}>
              {p.title}
            </option>
          ))}
        </select>
        {presets.find((p) => p.id === selectedPreset)?.description && (
          <p className="text-[11px] text-slate-400 leading-relaxed">
            {presets.find((p) => p.id === selectedPreset).description}
          </p>
        )}
      </div>

      {/* SQL Textarea */}
      <div className="flex-1 flex flex-col min-h-[200px]">
        <textarea
          value={sql}
          onChange={(e) => onSqlChange(e.target.value)}
          onKeyDown={handleKeyDown}
          spellCheck={false}
          placeholder="SELECT * FROM orders WHERE customer_id = 4821..."
          className="flex-1 w-full rounded-xl bg-slate-950 border border-slate-800 p-3.5 font-mono text-xs leading-relaxed text-emerald-300 focus:outline-none focus:border-emerald-500/70 resize-none"
        />
        <span className="mt-1.5 text-[11px] text-slate-500">
          Tip: Press <kbd className="px-1.5 py-0.5 bg-slate-800 rounded text-slate-300">Ctrl + Enter</kbd> to profile
        </span>
      </div>

      {error && (
        <div className="rounded-lg bg-rose-950/60 border border-rose-500/40 p-3 text-xs text-rose-200 flex items-start gap-2">
          <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {/* Telemetry Summary */}
      {planSummary && (
        <div className="grid grid-cols-3 gap-2 pt-2 border-t border-slate-800">
          <div className="rounded-lg bg-slate-950/90 border border-slate-800 p-2.5">
            <div className="text-[10px] uppercase text-slate-400 flex items-center gap-1">
              <Clock className="w-3 h-3 text-emerald-400" /> Exec Time
            </div>
            <div className="text-sm font-bold font-mono text-slate-100 mt-0.5">
              {planSummary.execution_time_ms} ms
            </div>
          </div>
          <div className="rounded-lg bg-slate-950/90 border border-slate-800 p-2.5">
            <div className="text-[10px] uppercase text-slate-400 flex items-center gap-1">
              <Cpu className="w-3 h-3 text-sky-400" /> Plan Time
            </div>
            <div className="text-sm font-bold font-mono text-slate-100 mt-0.5">
              {planSummary.planning_time_ms} ms
            </div>
          </div>
          <div className="rounded-lg bg-slate-950/90 border border-slate-800 p-2.5">
            <div className="text-[10px] uppercase text-slate-400">Planner Cost</div>
            <div className="text-sm font-bold font-mono text-amber-300 mt-0.5">
              {planSummary.root_total_cost.toLocaleString()}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
