import React, { useMemo } from "react";
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
} from "@xyflow/react";
import PlanNode from "./PlanNode.jsx";

const nodeTypes = { planNode: PlanNode };

function computeTreeLayout(rawNodes, rawEdges) {
  if (!rawNodes || rawNodes.length === 0) return { nodes: [], edges: [] };

  // Build parent -> children map (in our edges: source = child, target = parent)
  const childrenMap = {};
  const hasParent = new Set();
  rawNodes.forEach((n) => {
    childrenMap[n.id] = [];
  });
  rawEdges.forEach((e) => {
    if (childrenMap[e.target]) {
      childrenMap[e.target].push(e.source);
      hasParent.add(e.source);
    }
  });

  const roots = rawNodes.filter((n) => !hasParent.has(n.id));
  const xSpacing = 310;
  const ySpacing = 205;
  let leafIndex = 0;
  const positions = {};

  function assignPositions(nodeId, depth) {
    const kids = childrenMap[nodeId] || [];
    if (kids.length === 0) {
      positions[nodeId] = { x: leafIndex * xSpacing, y: depth * ySpacing };
      leafIndex += 1;
      return positions[nodeId].x;
    }
    const childXs = kids.map((kidId) => assignPositions(kidId, depth + 1));
    const avgX = childXs.reduce((acc, val) => acc + val, 0) / childXs.length;
    positions[nodeId] = { x: avgX, y: depth * ySpacing };
    return avgX;
  }

  roots.forEach((r) => assignPositions(r.id, 0));

  const flowNodes = rawNodes.map((n) => ({
    id: n.id,
    type: "planNode",
    position: positions[n.id] || { x: 0, y: n.depth * ySpacing },
    data: n,
  }));

  const flowEdges = rawEdges.map((e) => ({
    id: e.id,
    source: e.source,
    target: e.target,
    animated: true,
    style: { stroke: "#475569", strokeWidth: 2 },
  }));

  return { nodes: flowNodes, edges: flowEdges };
}

export default function PlanGraph({ plan }) {
  const { nodes, edges } = useMemo(() => {
    if (!plan) return { nodes: [], edges: [] };
    return computeTreeLayout(plan.nodes, plan.edges);
  }, [plan]);

  if (!plan) {
    return (
      <div className="h-full flex flex-col items-center justify-center text-slate-500 p-8 text-center">
        <p className="text-sm font-medium text-slate-300">No Execution Plan Loaded</p>
        <p className="text-xs mt-1 max-w-sm">
          Select a benchmark query or write your own SELECT statement and click{" "}
          <span className="text-emerald-400 font-semibold">Profile Query</span> to visualize the PostgreSQL plan tree.
        </p>
      </div>
    );
  }

  return (
    <div className="h-full w-full bg-slate-950">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        fitView
        fitViewOptions={{ padding: 0.25 }}
        minZoom={0.25}
        maxZoom={1.5}
      >
        <Background color="#1e293b" gap={20} />
        <Controls className="!bg-slate-900 !border-slate-700 !text-slate-200" />
        <MiniMap
          nodeColor={(n) => (n.data?.node_type === "Seq Scan" ? "#f43f5e" : "#10b981")}
          maskColor="rgba(2, 6, 23, 0.75)"
          className="!bg-slate-900 !border-slate-800"
        />
      </ReactFlow>
    </div>
  );
}
