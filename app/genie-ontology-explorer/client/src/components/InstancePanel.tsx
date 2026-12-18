import { useState } from 'react';
import { BookOpen, Check, Copy, Database, ExternalLink, GitBranch, Waypoints } from 'lucide-react';
import { Badge, Separator } from '@databricks/appkit-ui/react';
import { KG_LABEL, fmtEur, fmtInt, nodeColor, type Kg, type KgIncident } from '../lib/kg';

interface Props {
  kg: Kg;
  incident: KgIncident;
  onIncident: (id: string) => void;
  selectedId: string | null;
  onSelect: (id: string | null) => void;
}

function Section({ children, right }: { children: string; right?: string }) {
  return (
    <div className="mb-2.5 mt-6 flex items-baseline justify-between">
      <h3 className="text-[11px] font-semibold uppercase tracking-[0.09em] text-[color:var(--vt-slate)]">{children}</h3>
      {right && <span className="text-[11px] tabular-nums text-[color:var(--vt-slate)]">{right}</span>}
    </div>
  );
}

function Code({ title, icon, code, tone }: { title: string; icon: React.ReactNode; code: string; tone: 'neo' | 'dbx' }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="overflow-hidden rounded-xl border border-[color:var(--vt-line)]">
      <div className={`flex items-center gap-2 px-3 py-1.5 text-[11.5px] font-semibold ${tone === 'neo' ? 'bg-[#EEF7F3] text-[#0B7A5E]' : 'bg-[color:var(--vt-blue-50)] text-[#0052CC]'}`}>
        {icon}
        {title}
        <button type="button" aria-label="Copiar" className="ml-auto rounded p-0.5 opacity-70 hover:opacity-100"
          onClick={() => { void navigator.clipboard.writeText(code); setCopied(true); setTimeout(() => setCopied(false), 1200); }}>
          {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
        </button>
      </div>
      <pre className="overflow-x-auto bg-[#0B2739] px-3 py-2.5 text-[11px] leading-[1.55] text-[#DCE7F7]"><code>{code}</code></pre>
    </div>
  );
}

export function InstancePanel({ kg, incident, onIncident, selectedId, onSelect }: Props) {
  const node = selectedId ? incident.nodes.find((n) => n.id === selectedId) : undefined;
  const ge = incident.impacto.filter((r) => r.segmento === 'Gran Empresa');

  return (
    <aside className="flex h-full min-h-0 flex-col border-r border-[color:var(--vt-line)] bg-white">
      <div className="min-h-0 flex-1 overflow-y-auto overflow-x-hidden [scrollbar-width:thin]">
        <div className="px-6 pb-8 pt-5">
          <div className="flex items-center gap-2 text-[12px] text-[color:var(--vt-slate)]">
            <Waypoints className="h-4 w-4 text-[#0066FF]" /> Knowledge graph de instancias · <code className="text-[11px]">{kg.schema}</code>
          </div>
          <h2 className="mt-2 text-[22px] font-semibold leading-tight tracking-[-0.02em] text-[color:var(--vt-navy)]">
            La Ontology dice <span className="text-[#0066FF]">qué</span> es crítico.<br />El grafo dice <span className="text-[#E5484D]">a quién</span> afecta.
          </h2>

          {/* La regla viene de la Ontology */}
          <div className="mt-4 rounded-2xl border border-[#12A37F]/30 bg-[#12A37F]/[0.06] p-3.5">
            <div className="flex items-center gap-2 text-[11.5px] font-semibold text-[#0B7A5E]">
              <BookOpen className="h-4 w-4" /> Regla de negocio · Page «{kg.rule.page}»
            </div>
            <p className="mt-1 text-[13px] text-[color:var(--vt-ink)]">{kg.rule.text}</p>
            <p className="mt-1.5 text-[11.5px] text-[color:var(--vt-slate)]">
              En 2025: <b className="text-[color:var(--vt-ink)]">{fmtInt(kg.totals_2025.incidencias_criticas)}</b> incidencias críticas ·{' '}
              <b className="text-[color:var(--vt-ink)]">{fmtInt(kg.totals_2025.clientes_gran_empresa)}</b> impactos en clientes Gran Empresa ·{' '}
              <b className="text-[color:var(--vt-ink)]">{fmtEur(kg.totals_2025.ingresos_servicio_mes_eur)}</b> de ingresos de servicio mensuales expuestos
            </p>
          </div>

          <Section right={`${kg.incidents.length} de ${fmtInt(kg.totals_2025.incidencias_criticas)}`}>Incidencias críticas 2025</Section>
          <div className="space-y-1.5">
            {kg.incidents.map((i) => {
              const on = i.id === incident.id;
              return (
                <button key={i.id} type="button" onClick={() => onIncident(i.id)}
                  className={`w-full rounded-xl border px-3 py-2 text-left transition-colors ${on ? 'border-[#E5484D]/50 bg-[#E5484D]/[0.06]' : 'border-[color:var(--vt-line)] hover:bg-[color:var(--vt-blue-50)]'}`}>
                  <div className="flex items-center gap-2">
                    <span className={`h-2 w-2 rounded-full ${on ? 'bg-[#E5484D]' : 'bg-[#E5484D]/50'}`} />
                    <span className="text-[13px] font-semibold text-[color:var(--vt-ink)]">{i.id}</span>
                    <span className="text-[12px] text-[color:var(--vt-slate)]">· {i.provincia} · {i.tecnologia}</span>
                    <Badge variant="outline" className="ml-auto border-[#F59E0B]/40 bg-[#F59E0B]/10 px-1.5 py-0 text-[10.5px] text-[#9A6200]">{i.gran_empresa} Gran Empresa</Badge>
                  </div>
                  <div className="mt-0.5 pl-4 text-[11.5px] text-[color:var(--vt-slate)]">
                    {i.inicio} · {(i.duracion_min / 60).toLocaleString('es-ES', { maximumFractionDigits: 1 })} h · {i.causa}
                  </div>
                </button>
              );
            })}
          </div>

          <Section>Impacto calculado recorriendo el grafo</Section>
          <div className="grid grid-cols-2 gap-2">
            {[
              ['Líneas identificadas', fmtInt(incident.lineas)],
              ['Clientes', fmtInt(incident.clientes)],
              ['Clientes Gran Empresa', fmtInt(incident.gran_empresa)],
              ['Ingresos de servicio / mes', fmtEur(incident.ingresos)],
              ['Clientes afectados (red)', fmtInt(incident.clientes_afectados_red)],
              ['Incidencias en esta celda (2025)', fmtInt(incident.recurrencia_2025)],
            ].map(([k, v]) => (
              <div key={k} className="rounded-xl border border-[color:var(--vt-line)] px-3 py-2">
                <div className="text-[10.5px] uppercase tracking-[0.06em] text-[color:var(--vt-slate)]">{k}</div>
                <div className="text-[16px] font-semibold tabular-nums text-[color:var(--vt-navy)]">{v}</div>
              </div>
            ))}
          </div>
          {ge.length > 0 && (
            <p className="mt-2 text-[11.5px] text-[color:var(--vt-slate)]">
              Gran Empresa afectados: {ge.slice(0, 6).map((r) => r.cliente_id).join(', ')}{ge.length > 6 ? '…' : ''}
            </p>
          )}

          <Section>El mismo recorrido de 3 saltos</Section>
          <div className="space-y-2.5">
            <Code title="Cypher · si el grafo vive en Neo4j" icon={<GitBranch className="h-3.5 w-3.5" />} code={incident.cypher} tone="neo" />
            <Code title="SQL · función de Unity Catalog (herramienta para Genie y agentes)" icon={<Database className="h-3.5 w-3.5" />} code={incident.sql} tone="dbx" />
          </div>
          <p className="mt-2 text-[11.5px] leading-snug text-[color:var(--vt-slate)]">
            Nodos y aristas viven en tablas Delta gobernadas por Unity Catalog ({fmtInt(kg.size.nodos ?? 0)} nodos ·{' '}
            {fmtInt(kg.size.aristas ?? 0)} aristas): mismos permisos, linaje y auditoría. Se pueden cargar en Neo4j tal cual para
            recorridos profundos o algoritmos de grafo.
          </p>
          <div className="mt-2 flex gap-3 text-[12px]">
            <a href={kg.links.schema} target="_blank" rel="noreferrer" className="flex items-center gap-1 text-[#0066FF] hover:underline">
              Esquema en Unity Catalog <ExternalLink className="h-3 w-3" />
            </a>
            <a href={kg.links.function} target="_blank" rel="noreferrer" className="flex items-center gap-1 text-[#0066FF] hover:underline">
              Función impacto_incidencia <ExternalLink className="h-3 w-3" />
            </a>
          </div>

          {node && (
            <>
              <Separator className="my-5" />
              <div className="flex items-center gap-2">
                <span className="h-3 w-3 rounded-full" style={{ background: nodeColor(node) }} />
                <span className="text-[14px] font-semibold text-[color:var(--vt-ink)]">{node.label}</span>
                <Badge variant="outline" className="px-1.5 py-0 text-[10.5px]">{KG_LABEL[node.tipo]}</Badge>
                <button type="button" className="ml-auto text-[11.5px] text-[color:var(--vt-slate)] hover:text-[#0066FF]" onClick={() => onSelect(null)}>cerrar</button>
              </div>
              <code className="mt-1 block text-[11px] text-[color:var(--vt-slate)]">{node.id}</code>
              <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-[12px]">
                {Object.entries(node.props).filter(([k]) => k !== 'secundaria').map(([k, v]) => (
                  <div key={k} className="contents">
                    <dt className="text-[color:var(--vt-slate)]">{k.replaceAll('_', ' ')}</dt>
                    <dd className="text-[color:var(--vt-ink)]">{String(v)}</dd>
                  </div>
                ))}
              </dl>
              {node.tipo === 'Cliente' && (
                <p className="mt-2 text-[11.5px] text-[color:var(--vt-slate)]">
                  Recorrido resaltado: (Cliente)-[TITULAR_DE]→(Línea)-[SERVIDA_POR]→(Celda)←[AFECTA_A]-(Incidencia)
                </p>
              )}
            </>
          )}
        </div>
      </div>
    </aside>
  );
}
