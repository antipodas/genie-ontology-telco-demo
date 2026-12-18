import { z } from 'zod';

/** Esquema de la instantánea del knowledge graph de INSTANCIAS (scripts/build_kg_snapshot.py) */
const kgNodeSchema = z.object({
  id: z.string(),
  tipo: z.enum(['Incidencia', 'Celda', 'Provincia', 'Linea', 'Cliente', 'Tarifa']),
  label: z.string(),
  props: z.record(z.string(), z.union([z.string(), z.number(), z.null()])).default({}),
});

const kgEdgeSchema = z.object({
  s: z.string(),
  t: z.string(),
  r: z.enum(['AFECTA_A', 'UBICADA_EN', 'SERVIDA_POR', 'TITULAR_DE', 'CONTRATA']),
});

const impactoSchema = z.object({ cliente_id: z.string(), segmento: z.string(), lineas: z.number(), ingresos: z.number() });

const incidentSchema = z.object({
  id: z.string(),
  provincia: z.string(),
  tecnologia: z.string(),
  celda: z.string(),
  inicio: z.string(),
  duracion_min: z.number(),
  clientes_afectados_red: z.number(),
  causa: z.string(),
  lineas: z.number(),
  clientes: z.number(),
  gran_empresa: z.number(),
  ingresos: z.number(),
  recurrencia_2025: z.number(),
  impacto: z.array(impactoSchema),
  sql: z.string(),
  cypher: z.string(),
  nodes: z.array(kgNodeSchema),
  edges: z.array(kgEdgeSchema),
});

export const kgSchema = z.object({
  generated_at: z.string(),
  workspace: z.string(),
  schema: z.string(),
  size: z.record(z.string(), z.number()),
  totals_2025: z.object({ incidencias_criticas: z.number(), clientes_gran_empresa: z.number(), ingresos_servicio_mes_eur: z.number() }),
  rule: z.object({ page: z.string(), text: z.string() }),
  links: z.object({ schema: z.string(), function: z.string() }),
  incidents: z.array(incidentSchema),
});

export type Kg = z.infer<typeof kgSchema>;
export type KgIncident = z.infer<typeof incidentSchema>;
export type KgNode = z.infer<typeof kgNodeSchema>;
export type KgEdge = z.infer<typeof kgEdgeSchema>;
export type KgTipo = KgNode['tipo'];

export const KG_COLOR: Record<KgTipo, string> = {
  Incidencia: '#E5484D',
  Celda: '#0066FF',
  Provincia: '#0B2739',
  Linea: '#00A6A6',
  Cliente: '#6E4BFF',
  Tarifa: '#8A9BB5',
};

export const SEGMENT_COLOR: Record<string, string> = {
  'Gran Empresa': '#F59E0B',
  Pyme: '#6E4BFF',
  Residencial: '#8A6BFF',
};

export const KG_LABEL: Record<KgTipo, string> = {
  Incidencia: 'Incidencia',
  Celda: 'Celda',
  Provincia: 'Provincia',
  Linea: 'Línea',
  Cliente: 'Cliente',
  Tarifa: 'Tarifa',
};

export const REL_LABEL: Record<KgEdge['r'], string> = {
  AFECTA_A: 'AFECTA_A',
  UBICADA_EN: 'UBICADA_EN',
  SERVIDA_POR: 'SERVIDA_POR',
  TITULAR_DE: 'TITULAR_DE',
  CONTRATA: 'CONTRATA',
};

export function nodeColor(n: KgNode): string {
  if (n.tipo === 'Cliente') return SEGMENT_COLOR[String(n.props.segmento)] ?? KG_COLOR.Cliente;
  if (n.tipo === 'Incidencia' && n.props.secundaria === 'true') return n.props.critica === 'no' ? '#F2A1A4' : '#E5484D';
  return KG_COLOR[n.tipo];
}

/** Camino Cliente → Línea → Celda ← Incidencia principal (para resaltar el recorrido de 3 saltos) */
export function pathFrom(inc: KgIncident, nodeId: string): Set<string> {
  const s = new Set<string>();
  const n = inc.nodes.find((x) => x.id === nodeId);
  if (!n) return s;
  const main = `inc:${inc.id}`;
  const cel = `cel:${inc.celda}`;
  s.add(nodeId);
  if (n.tipo === 'Cliente') {
    for (const e of inc.edges) if (e.r === 'TITULAR_DE' && e.s === nodeId) s.add(e.t);
    s.add(cel);
    s.add(main);
  } else if (n.tipo === 'Linea') {
    for (const e of inc.edges) if (e.r === 'TITULAR_DE' && e.t === nodeId) s.add(e.s);
    for (const e of inc.edges) if (e.r === 'CONTRATA' && e.s === nodeId) s.add(e.t);
    s.add(cel);
    s.add(main);
  } else if (n.tipo === 'Tarifa') {
    for (const e of inc.edges) if (e.r === 'CONTRATA' && e.t === nodeId) s.add(e.s);
  } else {
    for (const e of inc.edges) {
      if (e.s === nodeId) s.add(e.t);
      if (e.t === nodeId) s.add(e.s);
    }
  }
  return s;
}

const eur = new Intl.NumberFormat('es-ES', { style: 'currency', currency: 'EUR', minimumFractionDigits: 2, maximumFractionDigits: 2 });
// de-DE: mismos separadores que es-ES pero agrupa también los números de 4 cifras (1.842)
const int = new Intl.NumberFormat('de-DE', { maximumFractionDigits: 0 });
export const fmtEur = (n: number) => eur.format(n);
export const fmtInt = (n: number) => int.format(n);
