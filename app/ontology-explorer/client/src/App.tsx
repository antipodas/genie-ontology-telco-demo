import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { ArrowLeft, ExternalLink, GitFork, Info, Network, Search, ShieldAlert, ShieldCheck, Waypoints, X } from 'lucide-react';
import {
  Alert, AlertDescription, AlertTitle, Badge, Empty, EmptyDescription, EmptyHeader, EmptyTitle, Input, Skeleton,
  ToggleGroup, ToggleGroupItem, Tooltip, TooltipContent, TooltipProvider, TooltipTrigger,
} from '@databricks/appkit-ui/react';
import { BRAND, EDGE_COLOR, TYPE_LABEL, buildIndex, domainColor, formatSnapshot, graphSchema, isPage, type Graph, type NodeType } from './lib/graph';
import { DomainGraph } from './components/DomainGraph';
import { RelationsGraph } from './components/RelationsGraph';
import { SidePanel, type Selection } from './components/SidePanel';
import { TYPE_ICON } from './components/icons';
import { InstanceGraph } from './components/InstanceGraph';
import { InstancePanel } from './components/InstancePanel';
import { KG_COLOR, SEGMENT_COLOR, kgSchema, type Kg } from './lib/kg';

type View = 'domains' | 'relations' | 'instances';
type Load = { state: 'loading' } | { state: 'error'; message: string } | { state: 'ready'; graph: Graph };

const norm = (s: string) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

export default function App() {
  const [load, setLoad] = useState<Load>({ state: 'loading' });

  useEffect(() => {
    fetch('/graph.json', { cache: 'no-store' })
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((j: unknown) => {
        const parsed = graphSchema.safeParse(j);
        setLoad(parsed.success ? { state: 'ready', graph: parsed.data } : { state: 'error', message: 'The graph.json file does not have the expected format.' });
      })
      .catch((e: Error) => setLoad({ state: 'error', message: e.message }));
  }, []);

  return (
    <TooltipProvider delayDuration={200}>
      <div className="flex h-screen flex-col bg-[color:var(--vt-bg)] font-sans text-[color:var(--vt-ink)]">
        {load.state === 'ready' ? (
          <Explorer graph={load.graph} />
        ) : (
          <>
            <Header />
            {load.state === 'loading' ? (
              <div className="grid flex-1 grid-cols-[420px_1fr] gap-0">
                <div className="space-y-4 border-r border-[color:var(--vt-line)] bg-white p-6">
                  <Skeleton className="h-12 w-2/3" />
                  <Skeleton className="h-24 w-full" />
                  <Skeleton className="h-40 w-full" />
                </div>
                <div className="grid place-items-center"><Skeleton className="h-72 w-72 rounded-full" /></div>
              </div>
            ) : (
              <div className="mx-auto mt-24 max-w-lg">
                <Alert variant="destructive">
                  <AlertTitle>Could not load the graph snapshot</AlertTitle>
                  <AlertDescription>
                    {load.message}. Regenerate the file with <code>python3 scripts/build_graph.py --profile &lt;profile&gt;</code> and redeploy the app.
                  </AlertDescription>
                </Alert>
              </div>
            )}
          </>
        )}
      </div>
    </TooltipProvider>
  );
}

function Header({ children }: { children?: ReactNode }) {
  return (
    <header className="relative z-10 flex h-16 shrink-0 items-center gap-4 border-b border-[color:var(--vt-line)] bg-white px-6">
      <div className="absolute inset-x-0 top-0 h-[3px] bg-gradient-to-r from-[#0066FF] via-[#3D8BFF] to-[#0066FF]" />
      <div className="flex items-center gap-3.5">
        <span className="text-[23px] font-bold leading-none tracking-[-0.035em] text-[#0066FF]">Viewo Telecom</span>
        <span className="h-6 w-px bg-[color:var(--vt-line)]" />
        <span className="text-[15px] font-semibold tracking-[-0.01em] text-[color:var(--vt-navy)]">Ontology Explorer</span>
        <Tooltip>
          <TooltipTrigger asChild>
            <Badge variant="outline" className="cursor-default border-[#0066FF]/25 bg-[#0066FF]/[0.06] text-[11px] font-medium text-[#0052CC]">
              In-house build · demo
            </Badge>
          </TooltipTrigger>
          <TooltipContent className="max-w-xs">
            Viewer built for this demo on top of the Unity Catalog and Discover APIs (domains, pages, certification tags and asset definitions).
            The official Unity Ontology view is Ontology Manager (Discover → Ontology), with review queue and usage metrics.
            This viewer adds the relations view between assets and the instance graph.
          </TooltipContent>
        </Tooltip>
      </div>
      <div className="ml-auto flex items-center gap-3">{children}</div>
    </header>
  );
}

function Explorer({ graph }: { graph: Graph }) {
  const index = useMemo(() => buildIndex(graph), [graph]);
  // direct links for the demo: ?view=relations&domain=Finance&node=<id>
  const initial = useMemo(() => {
    const qs = new URLSearchParams(window.location.search);
    const dom = qs.get('domain');
    const domId = dom ? graph.domains.find((d) => d.name.toLowerCase() === dom.toLowerCase() || d.id === dom)?.id : undefined;
    const nodeParam = qs.get('node');
    const nodeId = nodeParam ? index.nodes.find((n) => n.id === nodeParam || n.name === nodeParam)?.id : undefined;
    return {
      view: (qs.get('view') === 'relations' ? 'relations' : qs.get('view') === 'instances' ? 'instances' : 'domains') as View,
      incident: qs.get('incident'),
      focus: domId ?? graph.root,
      selection: (nodeId ? { kind: 'node', id: nodeId } : { kind: 'domain', id: domId ?? graph.root }) as Selection,
    };
  }, [graph, index]);
  const [view, setView] = useState<View>(initial.view);
  const [focus, setFocus] = useState<string>(initial.focus);
  const [selection, setSelection] = useState<Selection>(initial.selection);
  const [query, setQuery] = useState('');
  // instance knowledge graph (optional: if kg.json is missing, the view is hidden)
  const [kg, setKg] = useState<Kg | null>(null);
  const [incidentId, setIncidentId] = useState<string | null>(initial.incident);
  const [kgSel, setKgSel] = useState<string | null>(null);
  useEffect(() => {
    fetch('/kg.json', { cache: 'no-store' })
      .then((r) => (r.ok ? r.json() : null))
      .then((j: unknown) => {
        const p = j ? kgSchema.safeParse(j) : null;
        if (p?.success) setKg(p.data);
      })
      .catch(() => undefined);
  }, []);
  const incident = kg ? kg.incidents.find((i) => i.id === incidentId) ?? kg.incidents[0] : undefined;

  const matches = useMemo(() => {
    const q = norm(query.trim());
    if (q.length < 2) return null;
    return new Set(
      index.nodes
        .filter((n) => norm([n.name, n.description, isPage(n) ? n.synonyms.join(' ') : n.full_name ?? '', isPage(n) ? '' : n.title ?? ''].join(' ')).includes(q))
        .map((n) => n.id),
    );
  }, [query, index]);

  const selectDomain = useCallback((id: string) => {
    setFocus(id);
    setSelection({ kind: 'domain', id });
  }, []);
  const selectNode = useCallback(
    (id: string) => {
      const n = index.byId.get(id);
      if (!n) return;
      setSelection({ kind: 'node', id });
      if (view === 'domains' && n.domain !== focus && !(focus === graph.root && n.domain === graph.root)) setFocus(n.domain);
    },
    [index, view, focus, graph.root],
  );

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setQuery('');
        setSelection({ kind: 'domain', id: focus });
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [focus]);

  const selectedNodeId = selection.kind === 'node' ? selection.id : null;
  const focusName = graph.domains.find((d) => d.id === focus)?.name ?? focus;

  return (
    <>
      <Header>
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[color:var(--vt-slate)]" />
          <Input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && matches && matches.size) selectNode([...matches][0]);
            }}
            placeholder="Search assets, KPIs, terms…"
            aria-label="Search the ontology"
            className="h-9 w-72 rounded-xl border-[color:var(--vt-line)] bg-[color:var(--vt-bg)] pl-9 pr-16 text-[13px] focus-visible:ring-[#0066FF]/30"
          />
          {matches && (
            <span className="absolute right-2 top-1/2 flex -translate-y-1/2 items-center gap-1 text-[11px] text-[color:var(--vt-slate)]">
              {matches.size}
              <button type="button" aria-label="Clear search" onClick={() => setQuery('')} className="rounded p-0.5 hover:bg-[color:var(--vt-blue-50)]">
                <X className="h-3.5 w-3.5" />
              </button>
            </span>
          )}
        </div>
        <ToggleGroup
          type="single"
          value={view}
          onValueChange={(v) => {
            if (v === 'domains' || v === 'relations' || (v === 'instances' && kg)) setView(v as View);
          }}
          className="rounded-xl border border-[color:var(--vt-line)] bg-[color:var(--vt-bg)] p-0.5"
        >
          <ToggleGroupItem value="domains" className="gap-1.5 rounded-[10px] px-3 text-[13px] data-[state=on]:bg-white data-[state=on]:text-[#0066FF] data-[state=on]:shadow-sm">
            <Network className="h-4 w-4" /> Domains
          </ToggleGroupItem>
          <ToggleGroupItem value="relations" className="gap-1.5 rounded-[10px] px-3 text-[13px] data-[state=on]:bg-white data-[state=on]:text-[#0066FF] data-[state=on]:shadow-sm">
            <GitFork className="h-4 w-4" /> Relations
          </ToggleGroupItem>
          {kg && (
            <ToggleGroupItem value="instances" className="gap-1.5 rounded-[10px] px-3 text-[13px] data-[state=on]:bg-white data-[state=on]:text-[#E5484D] data-[state=on]:shadow-sm">
              <Waypoints className="h-4 w-4" /> Instances
            </ToggleGroupItem>
          )}
        </ToggleGroup>
        {!graph.workspace.includes('<') && (
          <a
            href={`${graph.workspace.replace(/\/$/, '')}/discover/ontology`}
            target="_blank"
            rel="noreferrer"
            className="flex items-center gap-1.5 rounded-xl border border-[color:var(--vt-line)] px-3 py-1.5 text-[12.5px] font-medium text-[#0052CC] hover:bg-[#0066FF]/[0.06]"
          >
            <ExternalLink className="h-3.5 w-3.5" /> Ontology Manager
          </a>
        )}
        <Tooltip>
          <TooltipTrigger asChild>
            <span className="flex cursor-default items-center gap-1.5 text-[12px] text-[color:var(--vt-slate)]">
              <Info className="h-4 w-4" /> {formatSnapshot(graph.generated_at)}
            </span>
          </TooltipTrigger>
          <TooltipContent className="max-w-xs">
            Snapshot generated from the workspace with scripts/build_graph.py: {graph.domains.length} domains, {graph.assets.length} assets,
            {' '}{graph.pages.length} pages and {graph.edges.length} relations in the catalog <b>{graph.catalog}</b>.
          </TooltipContent>
        </Tooltip>
      </Header>

      {view === 'instances' && kg && incident ? (
        <div className="grid min-h-0 flex-1 grid-cols-[440px_1fr]">
          <InstancePanel kg={kg} incident={incident} onIncident={(id) => { setIncidentId(id); setKgSel(null); }} selectedId={kgSel} onSelect={setKgSel} />
          <main className="vt-dots relative min-h-0 overflow-hidden">
            <InstanceGraph incident={incident} selectedId={kgSel} onSelect={setKgSel} />
            <InstanceLegend />
          </main>
        </div>
      ) : (
      <div className="grid min-h-0 flex-1 grid-cols-[420px_1fr]">
        <SidePanel graph={graph} index={index} selection={selection} onSelectDomain={selectDomain} onSelectNode={selectNode} />
        <main className="vt-dots relative min-h-0 overflow-hidden">
          {view === 'domains' && focus !== graph.root && (
            <div className="absolute left-5 top-5 z-10 flex items-center gap-2">
              <button type="button" onClick={() => selectDomain(graph.root)}
                className="flex items-center gap-1.5 rounded-full border border-[color:var(--vt-line)] bg-white/95 px-3.5 py-1.5 text-[12.5px] font-medium text-[color:var(--vt-ink)] shadow-[0_4px_14px_rgba(11,39,57,0.08)] backdrop-blur transition-colors hover:text-[#0066FF]">
                <ArrowLeft className="h-3.5 w-3.5" /> {graph.root}
              </button>
              <span className="rounded-full px-3 py-1.5 text-[12.5px] font-semibold text-white shadow-[0_4px_14px_rgba(0,102,255,0.25)]" style={{ background: domainColor(focus) }}>
                {focusName}
              </span>
            </div>
          )}

          {matches && matches.size === 0 ? (
            <div className="grid h-full place-items-center">
              <Empty>
                <EmptyHeader>
                  <EmptyTitle>No results for “{query}”</EmptyTitle>
                  <EmptyDescription>Try a KPI (ARPU, churn, NPS), a term (1Q25, non-payment) or a table name.</EmptyDescription>
                </EmptyHeader>
              </Empty>
            </div>
          ) : view === 'domains' ? (
            <DomainGraph graph={graph} index={index} focus={focus} selectedId={selectedNodeId} highlight={matches}
              onSelectDomain={selectDomain} onSelectNode={selectNode} />
          ) : (
            <RelationsGraph graph={graph} index={index} selectedId={selectedNodeId} highlight={matches}
              onSelectNode={selectNode} onClear={() => setSelection({ kind: 'domain', id: graph.root })} />
          )}

          <Legend view={view} />
        </main>
      </div>
      )}
    </>
  );
}

function InstanceLegend() {
  const items: [string, string][] = [
    ['Incident', KG_COLOR.Incident], ['Cell', KG_COLOR.Cell], ['Province', KG_COLOR.Province], ['Line', KG_COLOR.Line],
    ['Enterprise customer', SEGMENT_COLOR.Enterprise], ['Small business / residential customer', SEGMENT_COLOR['Small business']], ['Plan', KG_COLOR.Plan],
  ];
  return (
    <div className="absolute bottom-5 left-5 z-10 max-w-[600px] rounded-2xl border border-[color:var(--vt-line)] bg-white/95 px-4 py-3 shadow-[0_8px_24px_rgba(11,39,57,0.08)] backdrop-blur">
      <div className="flex flex-wrap items-center gap-x-3.5 gap-y-1.5 text-[11.5px] text-[color:var(--vt-slate)]">
        {items.map(([k, c]) => (
          <span key={k} className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full" style={{ background: c }} />{k}</span>
        ))}
      </div>
      <p className="mt-2 border-t border-[color:var(--vt-line)] pt-2 text-[10.5px] leading-snug text-[color:var(--vt-slate)]/90">
        Hover over a customer to see the path (Customer)→(Line)→(Cell)←(Incident). Real instances from ontology_demo.graph (Delta tables in Unity Catalog). Synthetic data.
      </p>
    </div>
  );
}

const LEGEND_TYPES: NodeType[] = ['metric_view', 'table', 'page', 'notebook', 'query', 'dashboard', 'genie_agent'];

function Legend({ view }: { view: View }) {
  return (
    <div className="absolute bottom-5 left-5 z-10 max-w-[560px] rounded-2xl border border-[color:var(--vt-line)] bg-white/95 px-4 py-3 shadow-[0_8px_24px_rgba(11,39,57,0.08)] backdrop-blur">
      <div className="flex flex-wrap items-center gap-x-3.5 gap-y-1.5 text-[11.5px] text-[color:var(--vt-slate)]">
        {view === 'domains'
          ? LEGEND_TYPES.map((t) => {
              const Icon = TYPE_ICON[t];
              return <span key={t} className="flex items-center gap-1.5"><Icon className="h-3.5 w-3.5 text-[#0066FF]" />{TYPE_LABEL[t]}</span>;
            })
          : (Object.entries(EDGE_COLOR) as [keyof typeof EDGE_COLOR, string][]).map(([k, c]) => (
              <span key={k} className="flex items-center gap-1.5"><span className="h-[2px] w-5 rounded" style={{ background: c }} />{k}</span>
            ))}
        <span className="flex items-center gap-1.5"><ShieldCheck className="h-3.5 w-3.5" style={{ color: BRAND.certified }} />certified</span>
        <span className="flex items-center gap-1.5"><ShieldAlert className="h-3.5 w-3.5" style={{ color: BRAND.deprecated }} />deprecated</span>
      </div>
      <p className="mt-2 border-t border-[color:var(--vt-line)] pt-2 text-[10.5px] leading-snug text-[color:var(--vt-slate)]/90">
        Built in-house for the demo, on top of the Unity Catalog and Discover APIs. The official view is Ontology Manager (Discover → Ontology). Synthetic data.
      </p>
    </div>
  );
}
