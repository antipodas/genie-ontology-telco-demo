import { z } from 'zod';

/** Schema of the INSTANCE knowledge graph snapshot (scripts/build_kg_snapshot.py) */
const kgNodeSchema = z.object({
  id: z.string(),
  type: z.enum(['Incident', 'Cell', 'Province', 'Line', 'Customer', 'Plan']),
  label: z.string(),
  properties: z.record(z.string(), z.union([z.string(), z.number(), z.null()])).default({}),
});

// Unknown edge types are accepted (fallback styling), so a newer or older snapshot never crashes the view.
const kgEdgeSchema = z.object({
  source: z.string(),
  target: z.string(),
  type: z.string(),
});

const impactSchema = z.object({
  customer_id: z.string(),
  segment: z.string(),
  lines: z.number(),
  revenue: z.number(),
});

const incidentSchema = z.object({
  id: z.string(),
  province: z.string(),
  technology: z.string(),
  cell: z.string(),
  start: z.string(),
  duration_min: z.number(),
  affected_customers_network: z.number(),
  cause: z.string(),
  lines: z.number(),
  customers: z.number(),
  enterprise: z.number(),
  revenue: z.number(),
  recurrence_2025: z.number(),
  impact: z.array(impactSchema),
  sql: z.string(),
  cypher: z.string(),
  nodes: z.array(kgNodeSchema),
  edges: z.array(kgEdgeSchema),
});

export const kgSchema = z.object({
  generated_at: z.string(),
  workspace: z.string(),
  schema: z.string(),
  size: z.object({ nodes: z.number(), edges: z.number() }),
  totals_2025: z.object({
    critical_incidents: z.number(),
    enterprise_customers: z.number(),
    service_revenue_monthly_eur: z.number(),
  }),
  rule: z.object({ page: z.string(), text: z.string() }),
  links: z.object({ schema: z.string(), function: z.string() }),
  incidents: z.array(incidentSchema),
});

export type Kg = z.infer<typeof kgSchema>;
export type KgIncident = z.infer<typeof incidentSchema>;
export type KgNode = z.infer<typeof kgNodeSchema>;
export type KgEdge = z.infer<typeof kgEdgeSchema>;
export type KgType = KgNode['type'];

export const KG_COLOR: Record<KgType, string> = {
  Incident: '#E5484D',
  Cell: '#0066FF',
  Province: '#0B2739',
  Line: '#00A6A6',
  Customer: '#6E4BFF',
  Plan: '#8A9BB5',
};

export const SEGMENT_COLOR: Record<string, string> = {
  Enterprise: '#F59E0B',
  'Small business': '#6E4BFF',
  Residential: '#8A6BFF',
};

export const KG_LABEL: Record<KgType, string> = {
  Incident: 'Incident',
  Cell: 'Cell',
  Province: 'Province',
  Line: 'Line',
  Customer: 'Customer',
  Plan: 'Plan',
};

export function nodeColor(n: KgNode): string {
  if (n.type === 'Customer') return SEGMENT_COLOR[String(n.properties.segment)] ?? KG_COLOR.Customer;
  if (n.type === 'Incident' && n.properties.secondary === 'true') return n.properties.critical === 'no' ? '#F2A1A4' : '#E5484D';
  return KG_COLOR[n.type];
}

/** Path Customer → Line → Cell ← main Incident (highlights the 3-hop path) */
export function pathFrom(inc: KgIncident, nodeId: string): Set<string> {
  const s = new Set<string>();
  const n = inc.nodes.find((x) => x.id === nodeId);
  if (!n) return s;
  const main = `inc:${inc.id}`;
  const cel = `cel:${inc.cell}`;
  s.add(nodeId);
  if (n.type === 'Customer') {
    for (const e of inc.edges) if (e.type === 'OWNS' && e.source === nodeId) s.add(e.target);
    s.add(cel);
    s.add(main);
  } else if (n.type === 'Line') {
    for (const e of inc.edges) if (e.type === 'OWNS' && e.target === nodeId) s.add(e.source);
    for (const e of inc.edges) if (e.type === 'SUBSCRIBES_TO' && e.source === nodeId) s.add(e.target);
    s.add(cel);
    s.add(main);
  } else if (n.type === 'Plan') {
    for (const e of inc.edges) if (e.type === 'SUBSCRIBES_TO' && e.target === nodeId) s.add(e.source);
  } else {
    for (const e of inc.edges) {
      if (e.source === nodeId) s.add(e.target);
      if (e.target === nodeId) s.add(e.source);
    }
  }
  return s;
}

const eur = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const int = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 });
export const fmtEur = (n: number) => `${eur.format(n)} €`;
export const fmtInt = (n: number) => int.format(n);
