import React, { useEffect, useState } from "react";
import { Database, Activity } from "lucide-react";
import {
  fetchHealth,
  fetchPresets,
  profileSql,
  simulateIndexes,
} from "./api/client.js";
import QueryEditor from "./components/QueryEditor.jsx";
import PlanGraph from "./components/PlanGraph.jsx";
import IndexSimulator from "./components/IndexSimulator.jsx";

export default function App() {
  const [health, setHealth] = useState(null);
  const [presets, setPresets] = useState([]);
  const [selectedPreset, setSelectedPreset] = useState("");
  const [sql, setSql] = useState("");

  const [profileData, setProfileData] = useState(null);
  const [profiling, setProfiling] = useState(false);
  const [profileError, setProfileError] = useState("");

  const [simulationResult, setSimulationResult] = useState(null);
  const [simulating, setSimulating] = useState(false);
  const [simulationError, setSimulationError] = useState("");

  useEffect(() => {
    fetchHealth()
      .then(setHealth)
      .catch(() => setHealth({ status: "offline" }));

    fetchPresets()
      .then((res) => {
        const list = res.presets || [];
        setPresets(list);
        if (list.length > 0) {
          setSelectedPreset(list[0].id);
          setSql(list[0].sql);
        }
      })
      .catch(() => {});
  }, []);

  const handleSelectPreset = (presetId) => {
    setSelectedPreset(presetId);
    const found = presets.find((p) => p.id === presetId);
    if (found) {
      setSql(found.sql);
      setSimulationResult(null);
    }
  };

  const handleRunProfile = async () => {
    setProfiling(true);
    setProfileError("");
    setSimulationResult(null);
    setSimulationError("");
    try {
      const data = await profileSql(sql);
      setProfileData(data);
    } catch (err) {
      setProfileError(err.message);
    } finally {
      setProfiling(false);
    }
  };

  const handleSimulate = async (ddls) => {
    setSimulating(true);
    setSimulationError("");
    try {
      const res = await simulateIndexes(sql, ddls);
      setSimulationResult(res);
    } catch (err) {
      setSimulationError(err.message);
    } finally {
      setSimulating(false);
    }
  };

  return (
    <div className="flex flex-col h-screen bg-slate-950 text-slate-100 overflow-hidden">
      {/* Top Navbar */}
      <header className="h-12 px-5 border-b border-slate-800 bg-slate-900/90 flex items-center justify-between shrink-0">
        <div className="flex items-center gap-2.5">
          <div className="w-7 h-7 rounded-lg bg-emerald-500/15 border border-emerald-500/40 flex items-center justify-center">
            <Activity className="w-4 h-4 text-emerald-400" />
          </div>
          <span className="font-bold tracking-tight text-sm text-slate-100">
            Query<span className="text-emerald-400">Lens</span>
          </span>
          <span className="hidden sm:inline text-xs text-slate-500 border-l border-slate-800 pl-2.5">
            SQL Execution Profiler & HypoPG Index Simulator
          </span>
        </div>

        <div className="flex items-center gap-3 text-xs">
          {health?.status === "ok" ? (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 font-mono">
              <Database className="w-3 h-3" />
              PG Ready · {health.orders_row_count?.toLocaleString()} orders · HypoPG{" "}
              {health.hypopg_enabled ? "ON" : "OFF"}
            </span>
          ) : (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-rose-500/10 border border-rose-500/30 text-rose-300 font-mono">
              DB Offline (Start Docker Compose)
            </span>
          )}
        </div>
      </header>

      {/* 3-Column Workbench */}
      <main className="flex-1 grid grid-cols-1 lg:grid-cols-12 min-h-0">
        <section className="lg:col-span-3 min-h-0 overflow-y-auto">
          <QueryEditor
            sql={sql}
            onSqlChange={setSql}
            presets={presets}
            selectedPreset={selectedPreset}
            onSelectPreset={handleSelectPreset}
            onRunProfile={handleRunProfile}
            loading={profiling}
            error={profileError}
            planSummary={profileData?.plan}
          />
        </section>

        <section className="lg:col-span-6 min-h-[380px] relative">
          <PlanGraph plan={profileData?.plan} />
        </section>

        <section className="lg:col-span-3 min-h-0 overflow-y-auto">
          <IndexSimulator
            diagnostics={profileData?.diagnostics}
            recommendations={profileData?.recommendations}
            onSimulate={handleSimulate}
            simulating={simulating}
            simulationResult={simulationResult}
            simulationError={simulationError}
          />
        </section>
      </main>
    </div>
  );
}
