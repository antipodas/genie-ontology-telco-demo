import { useState } from 'react';
import { ArrowDownLeft, ArrowUpRight, ChevronRight, ExternalLink, ShieldAlert, ShieldCheck } from 'lucide-react';
import { Badge, Button, Separator } from '@databricks/appkit-ui/react';
import {
  BRAND, EDGE_LABEL, EDGE_LABEL_IN, TYPE_LABEL, domainColor, formatInt, formatKpi, isPage,
  type Asset, type Graph, type GraphIndex, type GraphNode, type NodeType,
} from '../lib/graph';
import { DomainIcon, TYPE_ICON } from './icons';
import { Markdown } from './Markdown';

export type Selection = { kind: 'domain'; id: string } | { kind: 'node'; id: string };

interface Props {
  graph: Graph;
  index: GraphIndex;
  selection: Selection;
  onSelectDomain: (id: string) => void;
  onSelectNode: (id: string) => void;
}

const TYPE_GROUPS: NodeType[] = ['metric_view', 'table', 'view', 'dashboard', 'genie_agent', 'notebook', 'query'];

export function SidePanel({ graph, index, selection, onSelectDomain, onSelectNode }: Props) {
  const node = selection.kind === 'node' ? index.byId.get(selection.id) : undefined;
  const domainId = node ? node.domain : selection.id;
  const crumbs = domainId.split('/').map((_, i, arr) => arr.slice(0, i + 1).join('/'));

  return (
    <aside className="flex h-full min-h-0 flex-col border-r border-[color:var(--vt-line)] bg-white">
      <div className="flex items-center gap-1 px-6 pt-5 text-[12px] text-[color:var(--vt-slate)]">
        <button type="button" className="hover:text-[color:var(--vt-blue)]" onClick={() => onSelectDomain(graph.root)}>Ontología</button>
        {crumbs.map((c) => (
          <span key={c} className="flex items-center gap-1">
            <ChevronRight className="h-3.5 w-3.5 opacity-60" />
            <button type="button" className="hover:text-[color:var(--vt-blue)]" onClick={() => onSelectDomain(c)}>{c.split('/').pop()}</button>
          </span>
        ))}
        {node && (
          <span className="flex min-w-0 items-center gap-1">
            <ChevronRight className="h-3.5 w-3.5 opacity-60" />
            <span className="truncate font-medium text-[color:var(--vt-ink)]">{node.name.replace('Genie Ontology Demo · ', '')}</span>
          </span>
        )}
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto overflow-x-hidden [scrollbar-width:thin]">
        <div className="px-6 pb-8 pt-4">
          {node ? (
            <NodeDetail node={node} graph={graph} index={index} onSelectNode={onSelectNode} />
          ) : (
            <DomainOverview domainId={selection.id} graph={graph} index={index} onSelectDomain={onSelectDomain} onSelectNode={onSelectNode} />
          )}
        </div>
      </div>
    </aside>
  );
}

function SectionTitle({ children, count }: { children: string; count?: number }) {
  return (
    <div className="mb-2.5 mt-7 flex items-baseline justify-between">
      <h3 className="text-[11px] font-semibold uppercase tracking-[0.09em] text-[color:var(--vt-slate)]">{children}</h3>
      {count !== undefined && <span className="text-[11px] tabular-nums text-[color:var(--vt-slate)]">{count}</span>}
    </div>
  );
}

function CertBadge({ cert }: { cert: string | null | undefined }) {
  if (cert === 'certified')
    return <Badge variant="outline" className="gap-1 border-[#12A37F]/30 bg-[#12A37F]/10 px-1.5 py-0 text-[10.5px] font-medium text-[#0B7A5E]"><ShieldCheck className="h-3 w-3" />Certificado</Badge>;
  if (cert === 'deprecated')
    return <Badge variant="outline" className="gap-1 border-[#E5484D]/30 bg-[#E5484D]/10 px-1.5 py-0 text-[10.5px] font-medium text-[#B4252A]"><ShieldAlert className="h-3 w-3" />Deprecado</Badge>;
  return null;
}

function NodeRow({ n, onClick, meta }: { n: GraphNode; onClick: () => void; meta?: string }) {
  const Icon = TYPE_ICON[n.type];
  const c = domainColor(n.domain);
  const cert = isPage(n) ? null : n.certification;
  return (
    <button type="button" onClick={onClick}
      className="group flex w-full items-start gap-3 rounded-xl px-2.5 py-2 text-left transition-colors hover:bg-[color:var(--vt-blue-50)]">
      <span className="mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-lg" style={{ background: `${c}14`, color: cert === 'deprecated' ? BRAND.deprecated : c }}>
        <Icon className="h-4 w-4" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="flex items-center gap-2">
          <span className={`truncate text-[13px] font-medium text-[color:var(--vt-ink)] ${cert === 'deprecated' ? 'line-through decoration-[#E5484D]/60' : ''}`}>
            {n.name.replace('Genie Ontology Demo · ', '')}
          </span>
          <CertBadge cert={cert} />
        </span>
        <span className="mt-0.5 block truncate text-[11.5px] text-[color:var(--vt-slate)]">{meta ?? (n.description || TYPE_LABEL[n.type])}</span>
      </span>
    </button>
  );
}

function DomainOverview({ domainId, graph, index, onSelectDomain, onSelectNode }: {
  domainId: string; graph: Graph; index: GraphIndex; onSelectDomain: (id: string) => void; onSelectNode: (id: string) => void;
}) {
  const [more, setMore] = useState(false);
  const d = graph.domains.find((x) => x.id === domainId);
  const isRoot = domainId === graph.root;
  const c = isRoot ? BRAND.blue : domainColor(domainId);
  const all = index.nodes.filter((n) => index.inDomain(domainId, n));
  const assets = all.filter((n): n is Asset => !isPage(n));
  const pages = graph.pages.filter((p) => index.inDomain(domainId, p));
  const certified = assets.filter((a) => a.certification === 'certified').length;
  const deprecated = assets.filter((a) => a.certification === 'deprecated');
  const ids = new Set(all.map((n) => n.id));
  const rels = graph.edges.filter((e) => ids.has(e.source) || ids.has(e.target)).length;
  const KPI_ORDER = ['mv_ingresos', 'mv_churn', 'mv_nps', 'mv_disponibilidad_red'];
  const kpiAssets = assets.filter((a) => a.kpis && a.kpis.length).sort((x, y) => KPI_ORDER.indexOf(x.name) - KPI_ORDER.indexOf(y.name));
  const subs = index.children(domainId);
  const schemaKey = isRoot ? null : domainId.split('/').pop()?.toLowerCase();
  const owner = schemaKey ? graph.owners[schemaKey] : null;
  const pct = assets.length ? Math.round((certified / assets.length) * 100) : 0;

  return (
    <div>
      <div className="flex items-start gap-3.5">
        <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl shadow-[inset_0_0_0_1px_rgba(0,0,0,0.04)]" style={{ background: `linear-gradient(135deg, ${c}26, ${c}0D)`, color: c }}>
          <DomainIcon domainId={domainId} className="h-6 w-6" />
        </span>
        <div className="min-w-0">
          <h2 className="text-[22px] font-semibold leading-tight tracking-[-0.01em] text-[color:var(--vt-navy)]">{d?.name ?? domainId}</h2>
          <p className="mt-0.5 text-[13px] leading-snug text-[color:var(--vt-slate)]">{d?.subtitle || (isRoot ? 'Dominio raíz de la ontología' : '')}</p>
        </div>
      </div>
      {owner && (
        <p className="mt-3 text-[12px] text-[color:var(--vt-slate)]">
          <span className="font-medium text-[color:var(--vt-ink)]">Responsable: </span>
          {owner.match(/Propietario: ([^.]+)/)?.[1] ?? ', '}
        </p>
      )}
      {d?.description && (
        <p className={`mt-3 text-[13.5px] leading-relaxed text-[color:var(--vt-ink)]/85 ${more ? '' : 'line-clamp-3'}`}>
          {d.description}{' '}
        </p>
      )}
      {d?.description && d.description.length > 160 && (
        <button type="button" className="mt-1 text-[12.5px] font-medium text-[color:var(--vt-blue)] hover:underline" onClick={() => setMore(!more)}>
          {more ? 'Ver menos' : 'Ver más'}
        </button>
      )}

      <div className="mt-5 grid grid-cols-2 overflow-hidden rounded-2xl border border-[color:var(--vt-line)] bg-white shadow-[0_1px_2px_rgba(11,39,57,0.04)]">
        <Stat value={formatInt(assets.length)} label="activos de datos e IA" />
        <Stat value={formatInt(pages.length)} label="pages de glosario" left />
        <div className="col-span-2 border-t border-[color:var(--vt-line)] px-4 py-3.5">
          <div className="flex items-baseline justify-between">
            <span className="text-[26px] font-semibold tabular-nums tracking-[-0.02em] text-[color:var(--vt-navy)]">{pct} %</span>
            <span className="text-[12px] text-[color:var(--vt-slate)]">{certified} certificados · {deprecated.length} deprecados</span>
          </div>
          <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-[color:var(--vt-blue-50)]">
            <div className="h-full rounded-full bg-gradient-to-r from-[#0066FF] to-[#12A37F] transition-all duration-700" style={{ width: `${pct}%` }} />
          </div>
          <p className="mt-1.5 text-[11.5px] text-[color:var(--vt-slate)]">cobertura de certificación · {formatInt(rels)} relaciones</p>
        </div>
      </div>

      {subs.length > 0 && (
        <>
          <SectionTitle count={subs.length}>Subdominios</SectionTitle>
          <div className="space-y-1">
            {subs.map((s) => {
              const sc = domainColor(s.id);
              const n = index.nodes.filter((x) => index.inDomain(s.id, x)).length;
              return (
                <button key={s.id} type="button" onClick={() => onSelectDomain(s.id)}
                  className="flex w-full items-center gap-3 rounded-xl px-2.5 py-2 text-left transition-colors hover:bg-[color:var(--vt-blue-50)]">
                  <span className="grid h-8 w-8 place-items-center rounded-lg" style={{ background: `${sc}14`, color: sc }}><DomainIcon domainId={s.id} className="h-4 w-4" /></span>
                  <span className="min-w-0 flex-1">
                    <span className="block text-[13px] font-medium text-[color:var(--vt-ink)]">{s.name}</span>
                    <span className="block truncate text-[11.5px] text-[color:var(--vt-slate)]">{s.subtitle}</span>
                  </span>
                  <span className="text-[12px] tabular-nums text-[color:var(--vt-slate)]">{n}</span>
                  <ChevronRight className="h-4 w-4 text-[color:var(--vt-slate)]" />
                </button>
              );
            })}
          </div>
        </>
      )}

      {kpiAssets.length > 0 && (
        <>
          <SectionTitle>KPIs certificados · 2025</SectionTitle>
          <div className="grid grid-cols-2 gap-2">
            {kpiAssets.flatMap((a) => (a.kpis ?? []).slice(0, isRoot ? 1 : undefined).map((k) => (
              <button key={`${a.id}-${k.name}`} type="button" onClick={() => onSelectNode(a.id)}
                className="rounded-xl border border-[color:var(--vt-line)] bg-gradient-to-b from-white to-[color:var(--vt-bg)] px-3 py-2.5 text-left transition-all hover:-translate-y-px hover:border-[color:var(--vt-blue)]/40 hover:shadow-[0_6px_16px_rgba(0,102,255,0.10)]">
                <span className="block text-[11px] text-[color:var(--vt-slate)]">{k.name}</span>
                <span className="mt-0.5 block text-[17px] font-semibold tabular-nums tracking-[-0.01em] text-[color:var(--vt-navy)]">{formatKpi(k)}</span>
                <span className="mt-1 block truncate font-mono text-[10px] text-[color:var(--vt-slate)]/80">{a.name}</span>
              </button>
            )))}
          </div>
          <p className="mt-2 text-[11px] text-[color:var(--vt-slate)]">Fuente: metric views certificadas de Unity Catalog · ejercicio 2025 (datos sintéticos).</p>
        </>
      )}

      {pages.length > 0 && (
        <>
          <SectionTitle count={pages.length}>Pages de glosario</SectionTitle>
          <div className="space-y-0.5">{pages.map((p) => <NodeRow key={p.id} n={p} onClick={() => onSelectNode(p.id)} />)}</div>
        </>
      )}

      {deprecated.length > 0 && (
        <>
          <SectionTitle count={deprecated.length}>Deprecados (Genie los evita)</SectionTitle>
          <div className="space-y-0.5">{deprecated.map((a) => <NodeRow key={a.id} n={a} onClick={() => onSelectNode(a.id)} />)}</div>
        </>
      )}

      {TYPE_GROUPS.map((t) => {
        const items = assets.filter((a) => a.type === t && a.certification !== 'deprecated');
        if (!items.length) return null;
        return (
          <div key={t}>
            <SectionTitle count={items.length}>{`${TYPE_LABEL[t]}s`}</SectionTitle>
            <div className="space-y-0.5">
              {items.map((a) => (
                <NodeRow key={a.id} n={a} onClick={() => onSelectNode(a.id)}
                  meta={a.full_name ?? (a.description || TYPE_LABEL[a.type])} />
              ))}
            </div>
          </div>
        );
      })}
    </div>
  );
}

function Stat({ value, label, left }: { value: string; label: string; left?: boolean }) {
  return (
    <div className={`px-4 py-3.5 ${left ? 'border-l border-[color:var(--vt-line)]' : ''}`}>
      <div className="text-[26px] font-semibold tabular-nums tracking-[-0.02em] text-[color:var(--vt-navy)]">{value}</div>
      <div className="text-[12px] text-[color:var(--vt-slate)]">{label}</div>
    </div>
  );
}

function NodeDetail({ node, graph, index, onSelectNode }: { node: GraphNode; graph: Graph; index: GraphIndex; onSelectNode: (id: string) => void }) {
  const Icon = TYPE_ICON[node.type];
  const c = domainColor(node.domain);
  const cert = isPage(node) ? null : node.certification;
  const inc = index.incoming.get(node.id) ?? [];
  const out = index.outgoing.get(node.id) ?? [];
  return (
    <div>
      <div className="flex items-start gap-3.5">
        <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl" style={{ background: `linear-gradient(135deg, ${c}26, ${c}0D)`, color: cert === 'deprecated' ? BRAND.deprecated : c }}>
          <Icon className="h-6 w-6" />
        </span>
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[11px] font-semibold uppercase tracking-[0.09em]" style={{ color: c }}>{TYPE_LABEL[node.type]}</span>
            <CertBadge cert={cert} />
            {isPage(node) && node.state === 'PUBLISHED' && (
              <Badge variant="outline" className="border-[#0066FF]/25 bg-[#0066FF]/8 px-1.5 py-0 text-[10.5px] text-[#0052CC]">Publicada</Badge>
            )}
          </div>
          <h2 className="mt-1 break-words text-[20px] font-semibold leading-snug tracking-[-0.01em] text-[color:var(--vt-navy)]">
            {node.name.replace('Genie Ontology Demo · ', '')}
          </h2>
          {!isPage(node) && node.full_name && <p className="mt-1 break-all font-mono text-[11.5px] text-[color:var(--vt-slate)]">{node.full_name}</p>}
        </div>
      </div>

      {node.description && <p className="mt-4 text-[13.5px] leading-relaxed text-[color:var(--vt-ink)]/85">{node.description}</p>}

      {!isPage(node) && (node.rows != null || node.columns != null || node.benchmarks != null) && (
        <div className="mt-4 flex flex-wrap gap-2">
          {node.rows != null && <Chip label="filas" value={formatInt(node.rows)} />}
          {node.columns != null && <Chip label="columnas" value={formatInt(node.columns)} />}
          {node.benchmarks != null && <Chip label="preguntas de benchmark" value={formatInt(node.benchmarks)} />}
        </div>
      )}

      {!isPage(node) && node.kpis && (
        <>
          <SectionTitle>Medidas certificadas · 2025</SectionTitle>
          <div className="space-y-1.5">
            {node.kpis.map((k) => (
              <div key={k.name} className="flex items-baseline justify-between rounded-xl border border-[color:var(--vt-line)] px-3.5 py-2.5">
                <span className="text-[13px] text-[color:var(--vt-ink)]">{k.name}</span>
                <span className="text-[15px] font-semibold tabular-nums text-[color:var(--vt-navy)]">{formatKpi(k)}</span>
              </div>
            ))}
          </div>
        </>
      )}

      {isPage(node) && (
        <>
          {node.synonyms.length > 0 && (
            <div className="mt-4 flex flex-wrap gap-1.5">
              {node.synonyms.flatMap((s) => s.split(',')).map((s) => (
                <span key={s} className="rounded-full bg-[color:var(--vt-blue-50)] px-2.5 py-0.5 text-[11.5px] text-[color:var(--vt-blue-dark)]">{s.trim()}</span>
              ))}
            </div>
          )}
          <Separator className="my-5" />
          <Markdown source={node.body} />
        </>
      )}

      {inc.length > 0 && (
        <>
          <SectionTitle count={inc.length}>Relaciones entrantes</SectionTitle>
          <div className="space-y-0.5">
            {inc.map((e) => {
              const n = index.byId.get(e.source);
              return n ? <RelRow key={e.source} n={n} label={EDGE_LABEL_IN[e.kind]} icon="in" onClick={() => onSelectNode(n.id)} /> : null;
            })}
          </div>
        </>
      )}
      {out.length > 0 && (
        <>
          <SectionTitle count={out.length}>Relaciones salientes</SectionTitle>
          <div className="space-y-0.5">
            {out.map((e) => {
              const n = index.byId.get(e.target);
              return n ? <RelRow key={e.target} n={n} label={EDGE_LABEL[e.kind]} icon="out" onClick={() => onSelectNode(n.id)} /> : null;
            })}
          </div>
        </>
      )}

      <Button asChild className="mt-7 w-full gap-2 rounded-xl bg-[#0066FF] text-white shadow-[0_6px_18px_rgba(0,102,255,0.28)] hover:bg-[#0052CC]">
        <a href={node.url} target="_blank" rel="noopener noreferrer">
          Abrir en Databricks <ExternalLink className="h-4 w-4" />
        </a>
      </Button>
      <p className="mt-2 text-center text-[11px] text-[color:var(--vt-slate)]">Instantánea del {new Date(graph.generated_at).toLocaleDateString('es-ES')}</p>
    </div>
  );
}

function Chip({ label, value }: { label: string; value: string }) {
  return (
    <span className="rounded-lg border border-[color:var(--vt-line)] bg-[color:var(--vt-bg)] px-2.5 py-1 text-[12px] text-[color:var(--vt-slate)]">
      <span className="font-semibold tabular-nums text-[color:var(--vt-ink)]">{value}</span> {label}
    </span>
  );
}

function RelRow({ n, label, icon, onClick }: { n: GraphNode; label: string; icon: 'in' | 'out'; onClick: () => void }) {
  const Icon = TYPE_ICON[n.type];
  const c = domainColor(n.domain);
  const Dir = icon === 'in' ? ArrowDownLeft : ArrowUpRight;
  return (
    <button type="button" onClick={onClick} className="flex w-full items-center gap-3 rounded-xl px-2.5 py-2 text-left transition-colors hover:bg-[color:var(--vt-blue-50)]">
      <span className="grid h-7 w-7 shrink-0 place-items-center rounded-lg" style={{ background: `${c}14`, color: c }}><Icon className="h-3.5 w-3.5" /></span>
      <span className="min-w-0 flex-1">
        <span className="block truncate text-[13px] font-medium text-[color:var(--vt-ink)]">{n.name.replace('Genie Ontology Demo · ', '')}</span>
        <span className="block text-[11px] text-[color:var(--vt-slate)]">{TYPE_LABEL[n.type]} · {label}</span>
      </span>
      <Dir className="h-3.5 w-3.5 text-[color:var(--vt-slate)]" />
    </button>
  );
}
