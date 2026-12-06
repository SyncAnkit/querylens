import React from "react";
import { Handle, Position } from "@xyflow/react";
import { AlertTriangle, Database, HardDrive } from "lucide-react";

export default function PlanNode({ data }) {
  const share = data.time_share_pct || 0;
  const isHotspot = share >= 35 || data.node_type === "Seq Scan";
  const isWarning = share >= 15 && !isHotspot;

  const borderClass = isHotspot
    ? "border-rose-500/80 shadow-rose-500/15"
    : isWarning
    ? "border-amber-500/70 shadow-amber-500/10"
    : "border-slate-700/90";

  const badgeClass = isHotspot
    ? "bg-rose-500/20 text-rose-300 border-rose-500/40"
    : isWarning
    ? "bg-amber-500/20 text-amber-300 border-amber-500/40"
    : "bg-emerald-500/15 text-emerald-300 border-emerald-500/30";

  return (
    <div
      className={`w-[270px] rounded-xl bg-slate-900/95 backdrop-blur border ${borderClass} shadow-xl p-3 text-xs text-slate-200`}
    >
      <Handle type="target" position={Position.Bottom} className="!bg-slate-500 !w-2.5 !h-2.5" />

      {/* Header */}
      <div className="flex items-center justify-between gap-2 mb-1.5">
        <span className="font-bold text-slate-100 truncate">{data.node_type}</span>
        {data.actual_rows !== null && (
          <span className={`px-2 py-0.5 rounded-full border font-mono text-[10px] font-semibold ${badgeClass}`}>
            {data.exclusive_self_time_ms} ms ({share}%)
          </span>
        )}
      </div>

      {/* Relation / Index */}
      {(data.relation_name || data.index_name) && (
        <div className="flex items-center gap-1.5 text-[11px] text-sky-300 font-mono mb-2 truncate">
          <Database className="w-3 h-3 shrink-0" />
          <span className="truncate">
            {data.index_name ? `${data.index_name} on ${data.relation_name}` : data.relation_name}
          </span>
        </div>
      )}

      {/* Metrics Grid */}
      <div className="grid grid-cols-2 gap-1.5 bg-slate-950/80 rounded-lg p-2 border border-slate-800/80 font-mono text-[11px]">
        <div>
          <span className="text-slate-500 block text-[10px]">Plan Rows</span>
          <span>{data.plan_rows?.toLocaleString()}</span>
        </div>
        <div>
          <span className="text-slate-500 block text-[10px]">
            {data.actual_rows !== null ? "Actual Rows" : "Est. Cost"}
          </span>
          <span>
            {data.actual_rows !== null
              ? data.actual_rows.toLocaleString()
              : data.total_cost.toLocaleString()}
          </span>
        </div>
      </div>

      {/* Filter / Sort detail */}
      {(data.filter || data.index_cond || data.sort_method) && (
        <div className="mt-2 text-[10px] font-mono text-slate-400 bg-slate-950/50 rounded px-2 py-1 truncate">
          {data.index_cond || data.filter || data.sort_method}
        </div>
      )}

      {/* Warnings & Cache Hit */}
      <div className="mt-2 flex items-center justify-between text-[10px] text-slate-400">
        <span className="inline-flex items-center gap-1">
          <HardDrive className="w-3 h-3 text-slate-500" />
          Cache {data.cache_hit_pct}%
        </span>

        {data.is_cardinality_misestimate && (
          <span className="inline-flex items-center gap-1 text-amber-300 font-semibold">
            <AlertTriangle className="w-3 h-3" />
            {data.drift_ratio}x drift
          </span>
        )}
      </div>

      <Handle type="source" position={Position.Top} className="!bg-emerald-400 !w-2.5 !h-2.5" />
    </div>
  );
}
