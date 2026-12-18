import { z } from 'zod';

/** Esquema de la instantánea generada por scripts/build_graph.py */
const kpiSchema = z.object({
  name: z.string(),
  value: z.number(),
  format: z.enum(['eur', 'eur_m', 'pct', 'pct4', 'num1', 'int']),
  period: z.string(),
});

const assetSchema = z.object({
  id: z.string(),
  type: z.enum(['table', 'view', 'metric_view', 'dashboard', 'notebook', 'query', 'genie_agent']),
  name: z.string(),
  title: z.string().optional(),
  full_name: z.string().optional(),
  schema: z.string().optional(),
  domain: z.string(),
  certification: z.string().nullable().optional(),
  description: z.string().default(''),
  rows: z.number().nullable().optional(),
  columns: z.number().nullable().optional(),
  benchmarks: z.number().optional(),
  kpis: z.array(kpiSchema).optional(),
  url: z.string(),
});

const pageSchema = z.object({
  id: z.string(),
  type: z.literal('page'),
  name: z.string(),
  domain: z.string(),
  description: z.string().default(''),
  synonyms: z.array(z.string()).default([]),
  body: z.string().default(''),
  state: z.string().nullable().optional(),
  url: z.string(),
});

const domainSchema = z.object({
  id: z.string(),
  domain_id: z.string(),
  name: z.string(),
  parent: z.string().nullable(),
  subtitle: z.string().default(''),
  description: z.string().default(''),
});

const edgeSchema = z.object({
  source: z.string(),
  target: z.string(),
  kind: z.enum(['alimenta', 'consume', 'documenta', 'define']),
});

export const graphSchema = z.object({
  generated_at: z.string(),
  workspace: z.string(),
  catalog: z.string(),
  root: z.string(),
  domains: z.array(domainSchema),
  assets: z.array(assetSchema),
  pages: z.array(pageSchema),
  edges: z.array(edgeSchema),
  owners: z.record(z.string(), z.string().nullable()).default({}),
});

export type Graph = z.infer<typeof graphSchema>;
export type Domain = z.infer<typeof domainSchema>;
export type Asset = z.infer<typeof assetSchema>;
export type Page = z.infer<typeof pageSchema>;
export type Edge = z.infer<typeof edgeSchema>;
export type Kpi = z.infer<typeof kpiSchema>;
export type GraphNode = Asset | Page;
export type NodeType = GraphNode['type'];

export function isPage(n: GraphNode): n is Page {
  return n.type === 'page';
}

/** Paleta corporativa Viewo Telecom (azul Viewo Telecom + acentos por dominio) */
export const BRAND = {
  blue: '#0066FF',
  blueDark: '#0052CC',
  navy: '#0B2739',
  ink: '#1A2B44',
  slate: '#5A6B82',
  line: '#E3EAF5',
  bg: '#F6F9FF',
  blue50: '#EEF4FF',
  blue100: '#D9E7FF',
  certified: '#12A37F',
  deprecated: '#E5484D',
};

const DOMAIN_COLORS: Record<string, string> = {
  Finanzas: '#0066FF',
  Clientes: '#6E4BFF',
  Red: '#00A6A6',
};

export function domainColor(domainId: string): string {
  const leaf = domainId.split('/').pop() ?? domainId;
  return DOMAIN_COLORS[leaf] ?? BRAND.blue;
}

export const EDGE_COLOR: Record<Edge['kind'], string> = {
  alimenta: '#0066FF',
  consume: '#6E4BFF',
  documenta: '#8A9BB5',
  define: '#12A37F',
};

export const TYPE_LABEL: Record<NodeType, string> = {
  table: 'Tabla',
  view: 'Vista',
  metric_view: 'Metric view',
  dashboard: 'Dashboard',
  notebook: 'Notebook',
  query: 'Query',
  genie_agent: 'Genie Agent',
  page: 'Page',
};

/** etiqueta vista desde el ORIGEN (el destino ...) */
export const EDGE_LABEL: Record<Edge['kind'], string> = {
  alimenta: 'alimenta a',
  consume: 'lo consume',
  documenta: 'lo documenta',
  define: 'define',
};

/** etiqueta vista desde el DESTINO (el origen ...) */
export const EDGE_LABEL_IN: Record<Edge['kind'], string> = {
  alimenta: 'se alimenta de aquí',
  consume: 'fuente de datos',
  documenta: 'documentado aquí',
  define: 'lo define',
};

const eur = new Intl.NumberFormat('es-ES', { style: 'currency', currency: 'EUR', minimumFractionDigits: 2, maximumFractionDigits: 2 });
const eurM = new Intl.NumberFormat('es-ES', { style: 'currency', currency: 'EUR', notation: 'compact', maximumFractionDigits: 2 });
const int = new Intl.NumberFormat('es-ES', { maximumFractionDigits: 0 });
const num1 = new Intl.NumberFormat('es-ES', { minimumFractionDigits: 1, maximumFractionDigits: 1, signDisplay: 'exceptZero' });

export function formatKpi(k: Kpi): string {
  switch (k.format) {
    case 'eur':
      return eur.format(k.value);
    case 'eur_m':
      return eurM.format(k.value);
    case 'pct':
      return `${(k.value * 100).toLocaleString('es-ES', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} %`;
    case 'pct4':
      return `${(k.value * 100).toLocaleString('es-ES', { minimumFractionDigits: 4, maximumFractionDigits: 4 })} %`;
    case 'num1':
      return num1.format(k.value);
    default:
      return int.format(k.value);
  }
}

export function formatInt(n: number): string {
  return int.format(n);
}

export function formatSnapshot(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleString('es-ES', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}

/** Índices útiles derivados del grafo */
export function buildIndex(g: Graph) {
  const nodes: GraphNode[] = [...g.assets, ...g.pages];
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const inDomain = (domainId: string, n: GraphNode) => n.domain === domainId || n.domain.startsWith(domainId + '/');
  const outgoing = new Map<string, Edge[]>();
  const incoming = new Map<string, Edge[]>();
  for (const e of g.edges) {
    outgoing.set(e.source, [...(outgoing.get(e.source) ?? []), e]);
    incoming.set(e.target, [...(incoming.get(e.target) ?? []), e]);
  }
  const children = (domainId: string) => g.domains.filter((d) => d.parent === domainId);
  return { nodes, byId, inDomain, outgoing, incoming, children };
}

export type GraphIndex = ReturnType<typeof buildIndex>;
