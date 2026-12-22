import { useMemo, useState } from 'react';
import { BRAND, TYPE_LABEL, domainColor, type Graph, type GraphIndex, type GraphNode, type NodeType } from '../lib/graph';
import { DomainIcon, TYPE_ICON } from './icons';
import { ZoomCanvas } from './ZoomCanvas';

const W = 1200;
const H = 760;
const TYPE_ORDER: NodeType[] = ['metric_view', 'table', 'view', 'notebook', 'query', 'dashboard', 'genie_agent', 'page'];

interface Props {
  graph: Graph;
  index: GraphIndex;
  focus: string; // dominio enfocado (raíz = vista general)
  selectedId: string | null;
  highlight: Set<string> | null;
  onSelectDomain: (id: string) => void;
  onSelectNode: (id: string) => void;
}

interface Placed {
  node: GraphNode;
  x: number;
  y: number;
}

const trunc = (s: string, n: number) => (s.length > n ? s.slice(0, n - 1) + '…' : s);
const pt = (cx: number, cy: number, r: number, deg: number) => ({ x: cx + r * Math.cos((deg * Math.PI) / 180), y: cy + r * Math.sin((deg * Math.PI) / 180) });

export function DomainGraph({ graph, index, focus, selectedId, highlight, onSelectDomain, onSelectNode }: Props) {
  const [hover, setHover] = useState<string | null>(null);
  const isRoot = focus === graph.root;
  const subdomains = useMemo(() => index.children(graph.root).sort((a, b) => a.name.localeCompare(b.name)), [graph, index]);

  const layout = useMemo(() => {
    if (isRoot) {
      const root = { x: 470, y: H / 2, r: 138 };
      const subs = subdomains.map((d, i) => ({ d, x: 905, y: H / 2 + (i - (subdomains.length - 1) / 2) * 215, r: 84 }));
      const own = index.nodes.filter((n) => n.domain === graph.root).sort((a, b) => TYPE_ORDER.indexOf(a.type) - TYPE_ORDER.indexOf(b.type));
      const span = Math.min(150, own.length * 34);
      const placed: Placed[] = own.map((node, i) => ({
        node,
        ...pt(root.x, root.y, 255, 180 - span / 2 + (own.length === 1 ? span / 2 : (i * span) / (own.length - 1))),
      }));
      return { mode: 'root' as const, root, subs, placed };
    }
    const center = { x: W / 2, y: H / 2 - 18, r: 96 };
    const items = index.nodes
      .filter((n) => n.domain === focus)
      .sort((a, b) => TYPE_ORDER.indexOf(a.type) - TYPE_ORDER.indexOf(b.type) || a.name.localeCompare(b.name));
    const R = items.length > 12 ? 292 : items.length > 9 ? 272 : 252;
    const placed: Placed[] = items.map((node, i) => ({ node, ...pt(center.x, center.y, R, -90 + (i * 360) / Math.max(items.length, 1)) }));
    return { mode: 'focus' as const, center, placed };
  }, [isRoot, subdomains, index, graph.root, focus]);

  const pos = new Map(layout.placed.map((p) => [p.node.id, p]));
  const neighbours = useMemo(() => {
    const s = new Set<string>();
    const id = hover ?? selectedId;
    if (!id) return s;
    s.add(id);
    for (const e of graph.edges) {
      if (e.source === id) s.add(e.target);
      if (e.target === id) s.add(e.source);
    }
    return s;
  }, [hover, selectedId, graph.edges]);
  const active = hover ?? selectedId;
  const dim = (id: string) => (highlight && !highlight.has(id)) || (active !== null && pos.has(active) && !neighbours.has(id));

  const intraEdges = graph.edges.filter((e) => pos.has(e.source) && pos.has(e.target));
  const focusColor = domainColor(focus);
  const focusDomain = graph.domains.find((d) => d.id === focus);

  return (
    <ZoomCanvas
      width={W}
      height={H}
      resetKey={focus}
      onBackgroundClick={() => onSelectDomain(focus)}
      defs={
        <>
          <radialGradient id="g-root" cx="50%" cy="40%" r="65%">
            <stop offset="0%" stopColor="#FFFFFF" />
            <stop offset="100%" stopColor={BRAND.blue100} />
          </radialGradient>
          {[graph.root, ...subdomains.map((d) => d.id)].map((id) => (
            <radialGradient key={id} id={`g-${id.replace(/\W/g, '')}`} cx="50%" cy="38%" r="70%">
              <stop offset="0%" stopColor="#FFFFFF" />
              <stop offset="55%" stopColor={domainColor(id)} stopOpacity={0.05} />
              <stop offset="100%" stopColor={domainColor(id)} stopOpacity={0.13} />
            </radialGradient>
          ))}
          <filter id="soft" x="-50%" y="-50%" width="200%" height="200%">
            <feDropShadow dx="0" dy="6" stdDeviation="10" floodColor={BRAND.navy} floodOpacity="0.10" />
          </filter>
          <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M0,1 L9,5 L0,9 z" fill={BRAND.slate} opacity="0.55" />
          </marker>
        </>
      }
    >
      {layout.mode === 'root' ? (
        <g>
          {/* enlaces raíz → subdominios */}
          {layout.subs.map(({ d, x, y, r }) => {
            const sx = layout.root.x + layout.root.r * 0.92;
            const ex = x - r;
            return (
              <path
                key={d.id}
                d={`M${sx},${layout.root.y} C${(sx + ex) / 2},${layout.root.y} ${(sx + ex) / 2},${y} ${ex},${y}`}
                fill="none"
                stroke={domainColor(d.id)}
                strokeOpacity={hover === d.id ? 0.7 : 0.32}
                strokeWidth={hover === d.id ? 2.4 : 1.6}
                className="vt-draw"
              />
            );
          })}
          {/* activos transversales colgando de la raíz */}
          {layout.placed.map(({ node, x, y }) => (
            <line key={`l-${node.id}`} x1={layout.root.x} y1={layout.root.y} x2={x} y2={y} stroke={BRAND.blue} strokeOpacity={0.14} strokeDasharray="3 4" />
          ))}
          {/* raíz */}
          <g className="cursor-pointer" onClick={() => onSelectDomain(graph.root)} filter="url(#soft)">
            <circle cx={layout.root.x} cy={layout.root.y} r={layout.root.r} fill="url(#g-root)" stroke={BRAND.blue} strokeOpacity={selectedId === null ? 0.55 : 0.25} strokeWidth={selectedId === null ? 2.2 : 1.4} />
            <circle cx={layout.root.x} cy={layout.root.y} r={layout.root.r + 14} fill="none" stroke={BRAND.blue} strokeOpacity={0.08} strokeDasharray="2 6" className="vt-spin" />
          </g>
          <g pointerEvents="none">
            <g transform={`translate(${layout.root.x - 17}, ${layout.root.y - 52})`}>
              <DomainIcon domainId={graph.root} width={34} height={34} color={BRAND.blue} strokeWidth={1.6} />
            </g>
            <text x={layout.root.x} y={layout.root.y + 16} textAnchor="middle" className="vt-root-label">{graph.root}</text>
            <text x={layout.root.x} y={layout.root.y + 40} textAnchor="middle" className="vt-sub-label">
              {graph.domains.length - 1} subdominios · {graph.assets.length} activos · {graph.pages.length} pages
            </text>
          </g>
          {/* subdominios */}
          {layout.subs.map(({ d, x, y, r }, i) => {
            const c = domainColor(d.id);
            const count = index.nodes.filter((n) => index.inDomain(d.id, n)).length;
            const nPages = graph.pages.filter((p) => index.inDomain(d.id, p)).length;
            const h = hover === d.id;
            return (
              <g
                key={d.id}
                className="cursor-pointer vt-pop"
                style={{ animationDelay: `${120 + i * 90}ms` }}
                onMouseEnter={() => setHover(d.id)}
                onMouseLeave={() => setHover(null)}
                onClick={() => onSelectDomain(d.id)}
                opacity={highlight && !index.nodes.some((n) => highlight.has(n.id) && index.inDomain(d.id, n)) ? 0.35 : 1}
              >
                {index.nodes.filter((n) => index.inDomain(d.id, n)).map((n, k) => {
                  const p = pt(x, y, r + 16, (k * 360) / count - 90);
                  return <circle key={n.id} cx={p.x} cy={p.y} r={3.2} fill={c} opacity={0.55} />;
                })}
                <circle cx={x} cy={y} r={r} fill={`url(#g-${d.id.replace(/\W/g, '')})`} stroke={c} strokeOpacity={h ? 0.9 : 0.4} strokeWidth={h ? 2.4 : 1.4} filter="url(#soft)" />
                <g transform={`translate(${x - 12}, ${y - 38})`} pointerEvents="none">
                  <DomainIcon domainId={d.id} width={24} height={24} color={c} strokeWidth={1.8} />
                </g>
                <text x={x} y={y + 6} textAnchor="middle" className="vt-node-title" pointerEvents="none">{d.name}</text>
                <text x={x} y={y + 25} textAnchor="middle" className="vt-sub-label" pointerEvents="none">{count - nPages} activos · {nPages} pages</text>
              </g>
            );
          })}
          {layout.placed.map((p, i) => (
            <NodeGlyph key={p.node.id} p={p} delay={300 + i * 60} selected={selectedId === p.node.id} dim={dim(p.node.id)}
              onHover={setHover} onClick={onSelectNode} color={BRAND.blue} />
          ))}
        </g>
      ) : (
        <g>
          {/* radios centro → activos */}
          {layout.placed.map(({ node, x, y }) => (
            <line key={`s-${node.id}`} x1={layout.center.x} y1={layout.center.y} x2={x} y2={y} stroke={focusColor} strokeOpacity={dim(node.id) ? 0.04 : 0.13} />
          ))}
          {/* relaciones entre activos del dominio */}
          {intraEdges.map((e) => {
            const a = pos.get(e.source);
            const b = pos.get(e.target);
            if (!a || !b) return null;
            const mx = (a.x + b.x) / 2;
            const my = (a.y + b.y) / 2;
            const cx = mx + (layout.center.x - mx) * 0.45;
            const cy = my + (layout.center.y - my) * 0.45;
            const on = active !== null && (e.source === active || e.target === active);
            return (
              <path key={`${e.source}-${e.target}`} d={`M${a.x},${a.y} Q${cx},${cy} ${b.x},${b.y}`} fill="none"
                stroke={on ? focusColor : BRAND.slate} strokeOpacity={on ? 0.85 : active ? 0.06 : 0.22} strokeWidth={on ? 2 : 1.2}
                markerEnd="url(#arrow)" className="vt-draw" />
            );
          })}
          <g className="cursor-pointer" onClick={() => onSelectDomain(focus)} filter="url(#soft)">
            <circle cx={layout.center.x} cy={layout.center.y} r={layout.center.r} fill={`url(#g-${focus.replace(/\W/g, '')})`} stroke={focusColor} strokeOpacity={0.6} strokeWidth={2} className="vt-pop" />
          </g>
          <g pointerEvents="none">
            <g transform={`translate(${layout.center.x - 14}, ${layout.center.y - 44})`}>
              <DomainIcon domainId={focus} width={28} height={28} color={focusColor} strokeWidth={1.7} />
            </g>
            <text x={layout.center.x} y={layout.center.y + 8} textAnchor="middle" className="vt-node-title">{focusDomain?.name ?? focus}</text>
            <text x={layout.center.x} y={layout.center.y + 28} textAnchor="middle" className="vt-sub-label">{layout.placed.filter((p) => p.node.type !== 'page').length} activos · {layout.placed.filter((p) => p.node.type === 'page').length} pages</text>
          </g>
          {layout.placed.map((p, i) => (
            <NodeGlyph key={p.node.id} p={p} delay={80 + i * 45} selected={selectedId === p.node.id} dim={dim(p.node.id)}
              onHover={setHover} onClick={onSelectNode} color={focusColor} />
          ))}
        </g>
      )}
    </ZoomCanvas>
  );
}

function NodeGlyph({ p, delay, selected, dim, onHover, onClick, color }: {
  p: Placed; delay: number; selected: boolean; dim: boolean; color: string;
  onHover: (id: string | null) => void; onClick: (id: string) => void;
}) {
  const { node, x, y } = p;
  const Icon = TYPE_ICON[node.type];
  const cert = node.type === 'page' ? 'page' : node.certification;
  const deprecated = cert === 'deprecated';
  const label = node.type === 'notebook' && 'title' in node && node.title ? node.title.replace('Unity Ontology Demo · ', '') : node.name.replace('Unity Ontology Demo · ', '');
  return (
    <g
      className="cursor-pointer vt-node"
      style={{ transform: `translate(${x}px, ${y}px)`, animationDelay: `${delay}ms`, opacity: dim ? 0.22 : 1 }}
      onMouseEnter={() => onHover(node.id)}
      onMouseLeave={() => onHover(null)}
      onClick={(e) => {
        e.stopPropagation();
        onClick(node.id);
      }}
    >
      {selected && <circle r={36} fill={color} opacity={0.12} className="vt-pulse" />}
      <circle r={27} fill="#fff" stroke={deprecated ? BRAND.deprecated : color} strokeWidth={selected ? 2.6 : 1.6}
        strokeDasharray={deprecated ? '4 3' : undefined} filter="url(#soft)" />
      <g transform="translate(-11,-11)" pointerEvents="none">
        <Icon width={22} height={22} color={deprecated ? BRAND.deprecated : color} strokeWidth={1.7} />
      </g>
      {cert === 'certified' && (
        <g transform="translate(19,-19)" pointerEvents="none">
          <circle r={8} fill={BRAND.certified} stroke="#fff" strokeWidth={2} />
          <path d="M-3.5,0 L-1,2.6 L3.6,-2.6" fill="none" stroke="#fff" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" />
        </g>
      )}
      {deprecated && (
        <g transform="translate(19,-19)" pointerEvents="none">
          <circle r={8} fill={BRAND.deprecated} stroke="#fff" strokeWidth={2} />
          <path d="M0,-3.6 L0,0.8 M0,3.2 L0,3.4" stroke="#fff" strokeWidth={1.9} strokeLinecap="round" />
        </g>
      )}
      <text y={44} textAnchor="middle" className="vt-node-label" pointerEvents="none">{trunc(label, 23)}</text>
      <text y={58} textAnchor="middle" className="vt-node-type" pointerEvents="none">{TYPE_LABEL[node.type]}</text>
    </g>
  );
}
