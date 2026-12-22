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
        <button type="button" aria-label="Copy" className="ml-auto rounded p-0.5 opacity-70 hover:opacity-100"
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
  const enterprise = incident.impact.filter((r) => r.segment === 'Enterprise');

  return (
    <aside className="flex h-full min-h-0 flex-col border-r border-[color:var(--vt-line)] bg-white">
      <div className="min-h-0 flex-1 overflow-y-auto overflow-x-hidden [scrollbar-width:thin]">
        <div className="px-6 pb-8 pt-5">
          <div className="flex items-center gap-2 text-[12px] text-[color:var(--vt-slate)]">
            <Waypoints className="h-4 w-4 text-[#0066FF]" /> Instance knowledge graph · <code className="text-[11px]">{kg.schema}</code>
          </div>
          <h2 className="mt-2 text-[22px] font-semibold leading-tight tracking-[-0.02em] text-[color:var(--vt-navy)]">
            The Ontology says <span className="text-[#0066FF]">what</span> is critical.<br />The graph says <span className="text-[#E5484D]">who</span> is affected.
          </h2>

          {/* The business rule comes from the Ontology */}
          <div className="mt-4 rounded-2xl border border-[#12A37F]/30 bg-[#12A37F]/[0.06] p-3.5">
            <div className="flex items-center gap-2 text-[11.5px] font-semibold text-[#0B7A5E]">
              <BookOpen className="h-4 w-4" /> Business rule · Page “{kg.rule.page}”
            </div>
            <p className="mt-1 text-[13px] text-[color:var(--vt-ink)]">{kg.rule.text}</p>
            <p className="mt-1.5 text-[11.5px] text-[color:var(--vt-slate)]">
              In 2025: <b className="text-[color:var(--vt-ink)]">{fmtInt(kg.totals_2025.critical_incidents)}</b> critical incidents ·{' '}
              <b className="text-[color:var(--vt-ink)]">{fmtInt(kg.totals_2025.enterprise_customers)}</b> impacts on enterprise customers ·{' '}
              <b className="text-[color:var(--vt-ink)]">{fmtEur(kg.totals_2025.service_revenue_monthly_eur)}</b> of monthly service revenue exposed
            </p>
          </div>

          <Section right={`${kg.incidents.length} of ${fmtInt(kg.totals_2025.critical_incidents)}`}>Critical incidents 2025</Section>
          <div className="space-y-1.5">
            {kg.incidents.map((i) => {
              const on = i.id === incident.id;
              return (
                <button key={i.id} type="button" onClick={() => onIncident(i.id)}
                  className={`w-full rounded-xl border px-3 py-2 text-left transition-colors ${on ? 'border-[#E5484D]/50 bg-[#E5484D]/[0.06]' : 'border-[color:var(--vt-line)] hover:bg-[color:var(--vt-blue-50)]'}`}>
                  <div className="flex items-center gap-2">
                    <span className={`h-2 w-2 rounded-full ${on ? 'bg-[#E5484D]' : 'bg-[#E5484D]/50'}`} />
                    <span className="text-[13px] font-semibold text-[color:var(--vt-ink)]">{i.id}</span>
                    <span className="text-[12px] text-[color:var(--vt-slate)]">· {i.province} · {i.technology}</span>
                    <Badge variant="outline" className="ml-auto border-[#F59E0B]/40 bg-[#F59E0B]/10 px-1.5 py-0 text-[10.5px] text-[#9A6200]">{i.enterprise} Enterprise</Badge>
                  </div>
                  <div className="mt-0.5 pl-4 text-[11.5px] text-[color:var(--vt-slate)]">
                    {i.start} · {(i.duration_min / 60).toLocaleString('en-US', { maximumFractionDigits: 1 })} h · {i.cause}
                  </div>
                </button>
              );
            })}
          </div>

          <Section>Impact computed by traversing the graph</Section>
          <div className="grid grid-cols-2 gap-2">
            {[
              ['Lines identified', fmtInt(incident.lines)],
              ['Customers', fmtInt(incident.customers)],
              ['Enterprise customers', fmtInt(incident.enterprise)],
              ['Service revenue / month', fmtEur(incident.revenue)],
              ['Customers affected (network)', fmtInt(incident.affected_customers_network)],
              ['Incidents on this cell (2025)', fmtInt(incident.recurrence_2025)],
            ].map(([k, v]) => (
              <div key={k} className="rounded-xl border border-[color:var(--vt-line)] px-3 py-2">
                <div className="text-[10.5px] uppercase tracking-[0.06em] text-[color:var(--vt-slate)]">{k}</div>
                <div className="text-[16px] font-semibold tabular-nums text-[color:var(--vt-navy)]">{v}</div>
              </div>
            ))}
          </div>
          {enterprise.length > 0 && (
            <p className="mt-2 text-[11.5px] text-[color:var(--vt-slate)]">
              Enterprise customers affected: {enterprise.slice(0, 6).map((r) => r.customer_id).join(', ')}{enterprise.length > 6 ? '…' : ''}
            </p>
          )}

          <Section>The same 3-hop path</Section>
          <div className="space-y-2.5">
            <Code title="Cypher · if the graph lives in Neo4j" icon={<GitBranch className="h-3.5 w-3.5" />} code={incident.cypher} tone="neo" />
            <Code title="SQL · Unity Catalog function (tool for Genie and agents)" icon={<Database className="h-3.5 w-3.5" />} code={incident.sql} tone="dbx" />
          </div>
          <p className="mt-2 text-[11.5px] leading-snug text-[color:var(--vt-slate)]">
            Nodes and edges live in Delta tables governed by Unity Catalog ({fmtInt(kg.size.nodes)} nodes ·{' '}
            {fmtInt(kg.size.edges)} edges): same permissions, lineage and audit. They can be loaded into Neo4j as-is for deep traversals or graph algorithms.
          </p>
          <div className="mt-2 flex gap-3 text-[12px]">
            <a href={kg.links.schema} target="_blank" rel="noreferrer" className="flex items-center gap-1 text-[#0066FF] hover:underline">
              Schema in Unity Catalog <ExternalLink className="h-3 w-3" />
            </a>
            <a href={kg.links.function} target="_blank" rel="noreferrer" className="flex items-center gap-1 text-[#0066FF] hover:underline">
              Function incident_impact <ExternalLink className="h-3 w-3" />
            </a>
          </div>

          {node && (
            <>
              <Separator className="my-5" />
              <div className="flex items-center gap-2">
                <span className="h-3 w-3 rounded-full" style={{ background: nodeColor(node) }} />
                <span className="text-[14px] font-semibold text-[color:var(--vt-ink)]">{node.label}</span>
                <Badge variant="outline" className="px-1.5 py-0 text-[10.5px]">{KG_LABEL[node.type]}</Badge>
                <button type="button" className="ml-auto text-[11.5px] text-[color:var(--vt-slate)] hover:text-[#0066FF]" onClick={() => onSelect(null)}>close</button>
              </div>
              <code className="mt-1 block text-[11px] text-[color:var(--vt-slate)]">{node.id}</code>
              <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-[12px]">
                {Object.entries(node.properties).filter(([k]) => k !== 'secondary').map(([k, v]) => (
                  <div key={k} className="contents">
                    <dt className="text-[color:var(--vt-slate)]">{k.replaceAll('_', ' ')}</dt>
                    <dd className="text-[color:var(--vt-ink)]">{String(v)}</dd>
                  </div>
                ))}
              </dl>
              {node.type === 'Customer' && (
                <p className="mt-2 text-[11.5px] text-[color:var(--vt-slate)]">
                  Highlighted path: (Customer)-[OWNS]→(Line)-[SERVED_BY]→(Cell)←[AFFECTS]-(Incident)
                </p>
              )}
            </>
          )}
        </div>
      </div>
    </aside>
  );
}
