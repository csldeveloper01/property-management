import React, { useMemo, useState } from "react";

const NODE_COLORS = {
  evidence: { fill: "#DBEAFE", stroke: "#2563EB", text: "#1E3A8A" },
  maintenance: { fill: "#E0F2FE", stroke: "#0284C7", text: "#0C4A6E" },
  claim: { fill: "#FEF3C7", stroke: "#D97706", text: "#78350F" },
  event: { fill: "#DCFCE7", stroke: "#16A34A", text: "#14532D" },
  stakeholder: { fill: "#EDE9FE", stroke: "#7C3AED", text: "#4C1D95" },
  location: { fill: "#F1F5F9", stroke: "#64748B", text: "#0F172A" },
};

const EDGE_COLORS = {
  SUPPORTS: "#16A34A",
  CONTRADICTS: "#E11D48",
  DOCUMENTS_REPAIR: "#0284C7",
  INSUFFICIENT: "#D97706",
  LOCATED_AT: "#64748B",
  REFERS_TO: "#6366F1",
};

const COLUMNS = ["stakeholder", "evidence", "maintenance", "claim", "event", "location"];

export default function RelationshipGraph({ graph }) {
  const [selectedNode, setSelectedNode] = useState(null);

  const layout = useMemo(() => {
    const nodes = graph?.nodes || [];
    const edges = graph?.edges || [];
    if (!nodes.length) return { placed: [], edges: [], width: 900, height: 320 };

    const groups = {};
    for (const c of COLUMNS) groups[c] = [];
    for (const n of nodes) {
      const k = COLUMNS.includes(n.type) ? n.type : "evidence";
      groups[k].push(n);
    }

    // Collapse evidence + maintenance visually into same column so graph stays compact
    const colOrder = [
      { key: "stakeholder", x: 95, items: groups.stakeholder },
      { key: "evidence", x: 270, items: [...groups.evidence, ...groups.maintenance] },
      { key: "claim", x: 470, items: groups.claim },
      { key: "event", x: 670, items: groups.event },
      { key: "location", x: 830, items: groups.location },
    ];

    const maxRows = Math.max(1, ...colOrder.map((c) => c.items.length));
    const height = Math.max(300, maxRows * 74 + 70);
    const placed = [];
    const posById = {};

    for (const col of colOrder) {
      const count = col.items.length;
      const step = count > 1 ? (height - 90) / (count - 1) : 0;
      col.items.forEach((node, idx) => {
        const y = count === 1 ? height / 2 : 50 + idx * step;
        const p = { ...node, x: col.x, y };
        placed.push(p);
        posById[node.id] = p;
      });
    }

    const mappedEdges = edges
      .map((e, i) => ({
        ...e,
        id: i,
        from: posById[e.source],
        to: posById[e.target],
      }))
      .filter((e) => e.from && e.to);

    return { placed, edges: mappedEdges, width: 940, height };
  }, [graph]);

  if (!layout.placed.length) {
    return (
      <div className="p-8 text-center text-sm text-muted border border-dashed border-[#E2E8F0] dark:border-[#30404F] rounded-xl">
        No grounded relationships to graph yet. Run DAPCR analysis after adding evidence and claims.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="card p-4 overflow-x-auto">
        <div className="flex flex-wrap items-center gap-3 text-[11px] mb-3 text-muted">
          <span className="font-semibold">Click any node to inspect details</span>
          <span>·</span>
          {Object.entries(EDGE_COLORS).map(([label, color]) => (
            <span key={label} className="inline-flex items-center gap-1">
              <span className="w-3 h-0.5 inline-block" style={{ backgroundColor: color }} />
              {label.replace(/_/g, " ")}
            </span>
          ))}
        </div>

        <svg viewBox={`0 0 ${layout.width} ${layout.height}`} className="w-full min-w-[740px] h-auto">
          {/* Column headers */}
          {[
            { label: "Stakeholders", x: 95 },
            { label: "Evidence / Maint.", x: 270 },
            { label: "Claims", x: 470 },
            { label: "Events", x: 670 },
            { label: "Locations", x: 830 },
          ].map((h) => (
            <text
              key={h.label}
              x={h.x}
              y={22}
              textAnchor="middle"
              className="fill-slate-400 dark:fill-slate-500 text-[10px] font-semibold uppercase"
            >
              {h.label}
            </text>
          ))}

          {/* Edges */}
          {layout.edges.map((e) => {
            const color = EDGE_COLORS[e.type] || "#94A3B8";
            const isHighlighted =
              selectedNode && (e.source === selectedNode.id || e.target === selectedNode.id);
            const opacity = selectedNode ? (isHighlighted ? 0.95 : 0.16) : 0.6;
            const mx = (e.from.x + e.to.x) / 2;
            const d = `M ${e.from.x} ${e.from.y} C ${mx} ${e.from.y}, ${mx} ${e.to.y}, ${e.to.x} ${e.to.y}`;
            return (
              <path
                key={e.id}
                d={d}
                fill="none"
                stroke={color}
                strokeWidth={isHighlighted ? 2.4 : 1.5}
                strokeDasharray={e.type === "CONTRADICTS" ? "5,3" : undefined}
                opacity={opacity}
              >
                <title>{`${e.type}: ${e.explanation}`}</title>
              </path>
            );
          })}

          {/* Nodes */}
          {layout.placed.map((n) => {
            const style = NODE_COLORS[n.type] || NODE_COLORS.evidence;
            const active = selectedNode?.id === n.id;
            const w = 112;
            const h = 38;
            return (
              <g
                key={n.id}
                transform={`translate(${n.x - w / 2}, ${n.y - h / 2})`}
                className="cursor-pointer"
                onClick={() => setSelectedNode(active ? null : n)}
              >
                <rect
                  width={w}
                  height={h}
                  rx={8}
                  fill={style.fill}
                  stroke={active ? "#2563EB" : style.stroke}
                  strokeWidth={active ? 2.8 : 1.5}
                />
                <text
                  x={w / 2}
                  y={16}
                  textAnchor="middle"
                  fill={style.text}
                  className="text-[11px] font-bold"
                >
                  {String(n.label).slice(0, 14)}
                </text>
                <text
                  x={w / 2}
                  y={30}
                  textAnchor="middle"
                  fill="#475569"
                  className="text-[9px]"
                >
                  {String(n.subtitle || n.type).slice(0, 16)}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      {/* Selected Node Detail Panel */}
      {selectedNode && (
        <div className="card p-4 space-y-2 border-l-4 border-l-[#2563EB]">
          <div className="flex items-center justify-between gap-2">
            <div>
              <span className="text-[10px] font-semibold uppercase tracking-wide text-[#2563EB] dark:text-[#3B82F6]">
                {selectedNode.type}
              </span>
              <h4 className="text-sm font-bold">{selectedNode.label}</h4>
              {selectedNode.subtitle && <p className="text-xs text-muted">{selectedNode.subtitle}</p>}
            </div>
            <button onClick={() => setSelectedNode(null)} className="btn-secondary !px-2.5 !py-1 !text-xs">
              Close
            </button>
          </div>
          {selectedNode.meta && Object.keys(selectedNode.meta).length > 0 && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-2 border-t border-[#E2E8F0] dark:border-[#30404F] text-xs">
              {Object.entries(selectedNode.meta)
                .filter(([, v]) => v !== null && v !== undefined && v !== "")
                .map(([k, v]) => (
                  <div key={k}>
                    <span className="text-muted capitalize">{k.replace(/_/g, " ")}: </span>
                    <span className="font-medium">{String(v)}</span>
                  </div>
                ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
