import { useMemo, useState } from 'react';
import { forceCollide, forceLink, forceManyBody, forceSimulation, forceX, forceY, type SimulationLinkDatum, type SimulationNodeDatum } from 'd3-force';
import { BRAND, EDGE_COLOR, TYPE_LABEL, cleanName, domainColor, edgeColor, type Graph, type GraphIndex, type GraphNode } from '../lib/graph';
import { TYPE_ICON } from './icons';
import { ZoomCanvas } from './ZoomCanvas';

const W = 1200;
const H = 820;

/** Edge kinds without a marker of their own use the 'other' marker */
const markerKind = (kind: string) => (kind in EDGE_COLOR ? kind : 'other');

/** pseudo-aleatorio determinista: el grafo sale igual en cada carga */
function jitter(id: string, salt: number): number {
  let h = 2166136261 ^ salt;
  for (let i = 0; i < id.length; i++) h = Math.imul(h ^ id.charCodeAt(i), 16777619);
  return ((h >>> 0) % 1000) / 1000 - 0.5;
}

interface SimNode extends SimulationNodeDatum {
  id: string;
  node: GraphNode;
  leaf: string;
}
interface SimLink extends SimulationLinkDatum<SimNode> {
  kind: string;
}

interface Props {
  graph: Graph;
  index: GraphIndex;
  selectedId: string | null;
  highlight: Set<string> | null;
  onSelectNode: (id: string) => void;
  onClear: () => void;
}

export function RelationsGraph({ graph, index, selectedId, highlight, onSelectNode, onClear }: Props) {
  const [hover, setHover] = useState<string | null>(null);

  const { nodes, links, halos } = useMemo(() => {
    const anchors: Record<string, { x: number; y: number }> = {
      [graph.root]: { x: W / 2, y: 130 },
      Finance: { x: 290, y: 400 },
      Customers: { x: 910, y: 400 },
      Network: { x: W / 2, y: 610 },
    };
    const leafOf = (d: string) => (d === graph.root ? graph.root : d.split('/').pop() ?? d);
    const ns: SimNode[] = index.nodes.map((n) => {
      const leaf = leafOf(n.domain);
      const a = anchors[leaf] ?? { x: W / 2, y: H / 2 };
      return { id: n.id, node: n, leaf, x: a.x + jitter(n.id, 1) * 120, y: a.y + jitter(n.id, 2) * 120 };
    });
    const ls: SimLink[] = graph.edges.map((e) => ({ source: e.source, target: e.target, kind: e.kind }));
    const sim = forceSimulation<SimNode>(ns)
      .force('link', forceLink<SimNode, SimLink>(ls).id((d) => d.id).distance(95).strength(0.25))
      .force('charge', forceManyBody<SimNode>().strength(-330))
      .force('collide', forceCollide<SimNode>(40))
      .force('x', forceX<SimNode>((d) => (anchors[d.leaf] ?? { x: W / 2 }).x).strength(0.14))
      .force('y', forceY<SimNode>((d) => (anchors[d.leaf] ?? { y: H / 2 }).y).strength(0.14))
      .stop();
    for (let i = 0; i < 450; i++) sim.tick();
    const groups = new Map<string, SimNode[]>();
    for (const n of ns) groups.set(n.leaf, [...(groups.get(n.leaf) ?? []), n]);
    const hs = [...groups.entries()].map(([leaf, g]) => {
      const cx = g.reduce((s, n) => s + (n.x ?? 0), 0) / g.length;
      const cy = g.reduce((s, n) => s + (n.y ?? 0), 0) / g.length;
      const ds = g.map((n) => Math.hypot((n.x ?? 0) - cx, (n.y ?? 0) - cy)).sort((p, q) => p - q);
      const r = Math.min(ds[Math.floor(ds.length * 0.85)] ?? 0, leaf === graph.root ? 150 : 260) + 58;
      return { leaf, cx, cy, r, color: leaf === graph.root ? BRAND.blue : domainColor(leaf) };
    });
    return { nodes: ns, links: ls, halos: hs };
  }, [graph, index]);

  const byId = new Map(nodes.map((n) => [n.id, n]));
  const active = hover ?? selectedId;
  const near = useMemo(() => {
    const s = new Set<string>();
    if (!active) return s;
    s.add(active);
    for (const e of graph.edges) {
      if (e.source === active) s.add(e.target);
      if (e.target === active) s.add(e.source);
    }
    return s;
  }, [active, graph.edges]);
  const dimNode = (id: string) => (highlight !== null && !highlight.has(id)) || (active !== null && !near.has(id));

  return (
    <ZoomCanvas
      width={W}
      height={H}
      resetKey="relations"
      onBackgroundClick={onClear}
      defs={
        <>
          {[...Object.entries(EDGE_COLOR), ['other', '#8A9BB5']].map(([k, c]) => (
            <marker key={k} id={`ar-${k}`} viewBox="0 0 10 10" refX="10" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
              <path d="M0,1 L10,5 L0,9 z" fill={c} />
            </marker>
          ))}
          <filter id="soft-r" x="-50%" y="-50%" width="200%" height="200%">
            <feDropShadow dx="0" dy="4" stdDeviation="6" floodColor={BRAND.navy} floodOpacity="0.10" />
          </filter>
        </>
      }
    >
      {halos.map((h) => (
        <g key={h.leaf} pointerEvents="none">
          <circle cx={h.cx} cy={h.cy} r={h.r} fill={h.color} fillOpacity={0.045} stroke={h.color} strokeOpacity={0.22} strokeDasharray="3 6" />
          <text x={h.cx} y={h.cy - h.r + 22} textAnchor="middle" className="vt-halo-label" fill={h.color}>{h.leaf.toUpperCase()}</text>
        </g>
      ))}
      {links.map((l) => {
        const s = typeof l.source === 'object' ? l.source : byId.get(String(l.source));
        const t = typeof l.target === 'object' ? l.target : byId.get(String(l.target));
        if (!s || !t || s.x === undefined || s.y === undefined || t.x === undefined || t.y === undefined) return null;
        const len = Math.hypot(t.x - s.x, t.y - s.y) || 1;
        const ex = t.x - ((t.x - s.x) / len) * 25;
        const ey = t.y - ((t.y - s.y) / len) * 25;
        const on = active !== null && (s.id === active || t.id === active);
        return (
          <line key={`${s.id}>${t.id}`} x1={s.x} y1={s.y} x2={ex} y2={ey} stroke={edgeColor(l.kind)}
            strokeOpacity={on ? 0.95 : active ? 0.05 : 0.32} strokeWidth={on ? 2.2 : 1.2} markerEnd={`url(#ar-${markerKind(l.kind)})`} />
        );
      })}
      {nodes.map((n) => {
        const Icon = TYPE_ICON[n.node.type];
        const c = n.leaf === graph.root ? BRAND.blue : domainColor(n.leaf);
        const cert = n.node.type === 'page' ? null : n.node.certification;
        const sel = selectedId === n.id;
        const showLabel = sel || hover === n.id || near.has(n.id) || ['metric_view', 'page', 'dashboard', 'genie_agent'].includes(n.node.type);
        return (
          <g key={n.id} transform={`translate(${n.x ?? 0},${n.y ?? 0})`} className="cursor-pointer" opacity={dimNode(n.id) ? 0.18 : 1}
            onMouseEnter={() => setHover(n.id)} onMouseLeave={() => setHover(null)}
            onClick={(e) => { e.stopPropagation(); onSelectNode(n.id); }}>
            {sel && <circle r={30} fill={c} opacity={0.14} className="vt-pulse" />}
            <circle r={20} fill={n.node.type === 'page' ? BRAND.blue50 : '#fff'} stroke={cert === 'deprecated' ? BRAND.deprecated : c}
              strokeWidth={sel ? 2.6 : 1.5} strokeDasharray={cert === 'deprecated' ? '4 3' : undefined} filter="url(#soft-r)" />
            <g transform="translate(-9,-9)" pointerEvents="none">
              <Icon width={18} height={18} color={cert === 'deprecated' ? BRAND.deprecated : c} strokeWidth={1.8} />
            </g>
            {cert === 'certified' && <circle cx={14} cy={-14} r={5.5} fill={BRAND.certified} stroke="#fff" strokeWidth={1.6} />}
            {cert === 'deprecated' && <circle cx={14} cy={-14} r={5.5} fill={BRAND.deprecated} stroke="#fff" strokeWidth={1.6} />}
            {showLabel && (
              <g pointerEvents="none">
                <text y={34} textAnchor="middle" className="vt-node-label vt-label-halo">{cleanName(n.node.name).slice(0, 30)}</text>
                <text y={34} textAnchor="middle" className="vt-node-label">{cleanName(n.node.name).slice(0, 30)}</text>
                <text y={47} textAnchor="middle" className="vt-node-type">{TYPE_LABEL[n.node.type]}</text>
              </g>
            )}
          </g>
        );
      })}
    </ZoomCanvas>
  );
}
