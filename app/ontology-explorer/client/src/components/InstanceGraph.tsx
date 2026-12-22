import { useMemo, useState } from 'react';
import { forceCollide, forceLink, forceManyBody, forceRadial, forceSimulation, type SimulationLinkDatum, type SimulationNodeDatum } from 'd3-force';
import { BRAND } from '../lib/graph';
import { KG_LABEL, nodeColor, pathFrom, type KgIncident, type KgNode } from '../lib/kg';
import { ZoomCanvas } from './ZoomCanvas';

const W = 1200;
const H = 820;
const CX = 640;
const CY = 420;

/** radius of each ring around the cell */
const RING: Record<KgNode['type'], number> = { Cell: 0, Line: 150, Customer: 270, Plan: 390, Incident: 250, Province: 210 };
const SIZE: Record<KgNode['type'], number> = { Incident: 15, Cell: 22, Province: 15, Line: 9, Customer: 11, Plan: 12 };

function jitter(id: string, salt: number): number {
  let h = 2166136261 ^ salt;
  for (let i = 0; i < id.length; i++) h = Math.imul(h ^ id.charCodeAt(i), 16777619);
  return ((h >>> 0) % 1000) / 1000 - 0.5;
}

interface SimNode extends SimulationNodeDatum {
  id: string;
  node: KgNode;
}
interface SimLink extends SimulationLinkDatum<SimNode> {
  type: string;
}

interface Props {
  incident: KgIncident;
  selectedId: string | null;
  onSelect: (id: string | null) => void;
}

export function InstanceGraph({ incident, selectedId, onSelect }: Props) {
  const [hover, setHover] = useState<string | null>(null);
  const mainId = `inc:${incident.id}`;
  const celId = `cel:${incident.cell}`;

  const { nodes, links } = useMemo(() => {
    const secondary = incident.nodes.filter((n) => n.type === 'Incident' && n.id !== mainId).map((n) => n.id);
    const ns: SimNode[] = incident.nodes.map((n, i) => {
      const k = secondary.indexOf(n.id);
      if (k >= 0) {
        // arc to the left of the cell, next to the main incident: recurrence
        const span = Math.min(80, 22 * secondary.length);
        const ang = Math.PI + ((k + 0.5) / secondary.length - 0.5) * (span * Math.PI / 180) * 2;
        const x = CX + Math.cos(ang) * 330;
        const y = CY + Math.sin(ang) * 330 + (Math.abs(Math.sin(ang)) < 0.12 ? 70 : 0);
        return { id: n.id, node: n, x, y, fx: x, fy: y };
      }
      const r = RING[n.type];
      const ang = (i / incident.nodes.length) * Math.PI * 2 + jitter(n.id, 3);
      const base: SimNode = { id: n.id, node: n, x: CX + Math.cos(ang) * r, y: CY + Math.sin(ang) * r };
      if (n.id === celId) return { ...base, fx: CX, fy: CY };
      if (n.id === mainId) return { ...base, fx: CX - 420, fy: CY };
      if (n.type === 'Province') return { ...base, fx: CX + 0, fy: CY - 330 };
      return base;
    });
    const ls: SimLink[] = incident.edges.map((e) => ({ source: e.source, target: e.target, type: e.type }));
    const sim = forceSimulation<SimNode>(ns)
      .force('link', forceLink<SimNode, SimLink>(ls).id((d) => d.id).distance((l) => (l.type === 'SUBSCRIBES_TO' ? 150 : l.type === 'OWNS' ? 110 : 130)).strength(0.35))
      .force('charge', forceManyBody<SimNode>().strength(-140))
      .force('collide', forceCollide<SimNode>((d) => SIZE[d.node.type] + 9))
      .force('radial', forceRadial<SimNode>((d) => RING[d.node.type], CX, CY).strength((d) => (d.node.type === 'Incident' ? 0.05 : 0.55)))
      .stop();
    for (let i = 0; i < 420; i++) sim.tick();
    return { nodes: ns, links: ls };
  }, [incident, celId, mainId]);

  const byId = new Map(nodes.map((n) => [n.id, n]));
  const active = hover ?? selectedId;
  const path = useMemo(() => (active ? pathFrom(incident, active) : null), [active, incident]);
  const dim = (id: string) => path !== null && !path.has(id);
  const edgeOn = (s: string, t: string) => path !== null && path.has(s) && path.has(t);

  return (
    <ZoomCanvas width={W} height={H} resetKey={`kg-${incident.id}`} onBackgroundClick={() => onSelect(null)}
      defs={
        <>
          <marker id="kg-ar" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M0,1 L10,5 L0,9 z" fill="#8A9BB5" />
          </marker>
          <marker id="kg-ar-on" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M0,1 L10,5 L0,9 z" fill="#E5484D" />
          </marker>
          <filter id="kg-soft" x="-50%" y="-50%" width="200%" height="200%">
            <feDropShadow dx="0" dy="3" stdDeviation="5" floodColor={BRAND.navy} floodOpacity="0.12" />
          </filter>
        </>
      }
    >
      {/* guide rings */}
      {[150, 270, 390].map((r, i) => (
        <g key={r} pointerEvents="none">
          <circle cx={CX} cy={CY} r={r} fill="none" stroke="#0066FF" strokeOpacity={0.09} strokeDasharray="2 7" />
          <text x={CX + r * 0.71 + 6} y={CY - r * 0.71 - 6} className="vt-halo-label" fill="#5A6B82" fontSize={10}>
            {['LINES', 'CUSTOMERS', 'PLANS'][i]}
          </text>
        </g>
      ))}

      {links.map((l) => {
        const s = typeof l.source === 'object' ? l.source : byId.get(String(l.source));
        const t = typeof l.target === 'object' ? l.target : byId.get(String(l.target));
        if (!s || !t || s.x === undefined || s.y === undefined || t.x === undefined || t.y === undefined) return null;
        const len = Math.hypot(t.x - s.x, t.y - s.y) || 1;
        const pad = SIZE[t.node.type] + 4;
        const ex = t.x - ((t.x - s.x) / len) * pad;
        const ey = t.y - ((t.y - s.y) / len) * pad;
        const on = edgeOn(s.id, t.id);
        const affects = l.type === 'AFFECTS';
        const main = affects && s.id === mainId;
        const hot = on || main || affects;
        return (
          <g key={`${s.id}>${t.id}`}>
            <line x1={s.x} y1={s.y} x2={ex} y2={ey}
              stroke={hot ? '#E5484D' : '#8A9BB5'}
              strokeOpacity={on ? 0.95 : path ? 0.06 : main ? 0.8 : affects ? 0.45 : 0.3}
              strokeDasharray={affects && !main && !on ? '4 4' : undefined}
              strokeWidth={on ? 2.4 : main ? 2.6 : affects ? 1.4 : 1} markerEnd={hot ? 'url(#kg-ar-on)' : 'url(#kg-ar)'}
              className={on ? 'vt-flow' : undefined} />
            {(on || main) && (
              <text x={(s.x + ex) / 2} y={(s.y + ey) / 2 - 5} textAnchor="middle" className="vt-node-type" fill="#B4252A" fontSize={9.5} pointerEvents="none">
                {l.type}
              </text>
            )}
          </g>
        );
      })}

      {nodes.map((n) => {
        const c = nodeColor(n.node);
        const r = SIZE[n.node.type];
        const sel = selectedId === n.id;
        const big = ['Incident', 'Cell', 'Province', 'Plan'].includes(n.node.type);
        const isSecondary = n.node.type === 'Incident' && n.node.properties.secondary === 'true';
        const showLabel = sel || hover === n.id || (path?.has(n.id) ?? false) || (big && !isSecondary);
        const isEnterprise = n.node.type === 'Customer' && n.node.properties.segment === 'Enterprise';
        return (
          <g key={n.id} transform={`translate(${n.x ?? 0},${n.y ?? 0})`} className="cursor-pointer" opacity={dim(n.id) ? 0.14 : 1}
            onMouseEnter={() => setHover(n.id)} onMouseLeave={() => setHover(null)}
            onClick={(e) => { e.stopPropagation(); onSelect(n.id); }}>
            {(sel || n.id === mainId) && <circle r={r + 10} fill={c} opacity={0.16} className="vt-pulse" />}
            <circle r={r} fill={n.node.type === 'Cell' || n.node.type === 'Incident' || n.node.type === 'Province' ? c : '#fff'}
              stroke={c} strokeWidth={sel ? 3 : isEnterprise ? 2.6 : 1.6} filter="url(#kg-soft)" />
            {n.node.type === 'Customer' && <circle r={r - 5} fill={c} opacity={isEnterprise ? 0.9 : 0.35} />}
            {n.node.type === 'Line' && <circle r={3} fill={c} />}
            {showLabel && (
              <g pointerEvents="none">
                <text y={r + 13} textAnchor="middle" className="vt-node-label vt-label-halo">{n.node.label.slice(0, 26)}</text>
                <text y={r + 13} textAnchor="middle" className="vt-node-label">{n.node.label.slice(0, 26)}</text>
                <text y={r + 25} textAnchor="middle" className="vt-node-type">
                  {n.node.type === 'Customer' ? String(n.node.properties.segment) : KG_LABEL[n.node.type]}
                </text>
              </g>
            )}
          </g>
        );
      })}
    </ZoomCanvas>
  );
}
