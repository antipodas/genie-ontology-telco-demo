#!/usr/bin/env python3
"""
Snapshot of the INSTANCE KNOWLEDGE GRAPH for the "Instances" view of the
"Viewo Telecom · Ontology Explorer" app (Unity Ontology Demo).

Reads from ontology_demo.graph (sql/05_knowledge_graph.sql):
  - the critical incidents of 2025 with the most impact (Ontology rule),
  - and, for each one, its neighbourhood in the graph:
      (Incident)-[AFFECTS]->(Cell)-[LOCATED_IN]->(Province)
      (Cell)<-[SERVED_BY]-(Line)<-[OWNS]-(Customer)
      (Line)-[SUBSCRIBES_TO]->(Plan)
      other 2025 incidents on the same cell (recurrence).

Usage:  python3 scripts/build_kg_snapshot.py --profile <profile> [--n 6]
Output: app/ontology-explorer/client/public/kg.json
"""
import argparse
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from anonymize_snapshot import anonymize  # noqa: E402
import os
import time

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import StatementState

OUT = "app/ontology-explorer/client/public/kg.json"

CYPHER = """MATCH (i:Incident {node_id: $id})-[:AFFECTS]->(c:Cell)
      <-[:SERVED_BY]-(l:Line)<-[:OWNS]-(cl:Customer)
RETURN cl.node_id, cl.segment, count(l) AS lines"""

SQL_TEMPLATE = "SELECT * FROM ontology_demo.graph.incident_impact('{id}')\nORDER BY monthly_service_revenue_eur DESC"


def sql(w, wh, q):
    r = w.statement_execution.execute_statement(statement=q, warehouse_id=wh, wait_timeout="50s")
    while r.status.state in (StatementState.PENDING, StatementState.RUNNING):
        time.sleep(2)
        r = w.statement_execution.get_statement(r.statement_id)
    if r.status.state != StatementState.SUCCEEDED:
        raise RuntimeError(f"{q[:120]} -> {r.status.error.message if r.status.error else r.status.state}")
    cols = [c.name for c in r.manifest.schema.columns]
    return [dict(zip(cols, row)) for row in (r.result.data_array or [])]


def lit(xs):
    return ", ".join("'" + x.replace("'", "''") + "'" for x in xs) or "''"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", required=True)
    ap.add_argument("--warehouse-id")
    ap.add_argument("--n", type=int, default=6, help="number of critical incidents to include")
    a = ap.parse_args()
    w = WorkspaceClient(profile=a.profile)
    wh = a.warehouse_id or [x for x in w.warehouses.list()][0].id
    host = w.config.host.rstrip("/")

    # Critical 2025 incidents with the most enterprise customers; one per province to add variety
    top = sql(w, wh, f"""
        SELECT * FROM (
          SELECT v.*, row_number() OVER (PARTITION BY province ORDER BY enterprise_customers DESC, monthly_service_revenue_eur DESC) rp
          FROM ontology_demo.graph.v_critical_incident_impact v
          WHERE year(start_time) = 2025)
        WHERE rp = 1
        ORDER BY enterprise_customers DESC, affected_customers DESC
        LIMIT {a.n}""")

    totals = sql(w, wh, """
        SELECT count(*) AS incidents, sum(enterprise_customers) AS enterprise_customers,
               round(sum(monthly_service_revenue_eur), 2) AS revenue
        FROM ontology_demo.graph.v_critical_incident_impact WHERE year(start_time) = 2025""")[0]
    sizes = sql(w, wh, """
        SELECT 'nodes' AS k, count(*) AS n FROM ontology_demo.graph.nodes
        UNION ALL SELECT 'edges', count(*) FROM ontology_demo.graph.edges""")

    incidents = []
    for t in top:
        iid, cel = t["incident_id"], t["cell_id"]
        nodes, edges = {}, []

        def add(nid, ntype, label, props=None):
            nodes.setdefault(nid, {"id": nid, "type": ntype, "label": label, "properties": props or {}})

        add(f"inc:{iid}", "Incident", iid, {
            "start_time": t["start_time"][:16].replace("T", " "), "duration_min": t["duration_min"],
            "affected_customers_network": t["affected_customers"], "cause": t["cause"], "incident_type": t["incident_type"],
            "critical": "yes (Ontology rule)"})
        add(f"cel:{cel}", "Cell", cel, {"technology": t["technology"], "province": t["province"]})
        add(f"prov:{t['province']}", "Province", t["province"])
        edges += [{"source": f"inc:{iid}", "target": f"cel:{cel}", "type": "AFFECTS"},
                  {"source": f"cel:{cel}", "target": f"prov:{t['province']}", "type": "LOCATED_IN"}]

        rows = sql(w, wh, f"""
            SELECT s.line_id, l.line_type, l.line_status, l.customer_id, d.segment, p.plan_id, p.plan_name,
                   p.monthly_fee_eur
            FROM ontology_demo.graph.line_cell_service s
            JOIN ontology_demo.customers.dim_line l USING (line_id)
            JOIN ontology_demo.customers.dim_customer d USING (customer_id)
            JOIN ontology_demo.customers.dim_plan p ON p.plan_id = l.plan_id
            WHERE s.cell_id = '{cel}'""")
        for r in rows:
            lin, cli, pla = f"lin:{r['line_id']}", f"cus:{r['customer_id']}", f"plan:{r['plan_id']}"
            add(lin, "Line", r["line_id"], {"line_type": r["line_type"], "status": r["line_status"]})
            add(cli, "Customer", r["customer_id"], {"segment": r["segment"]})
            add(pla, "Plan", r["plan_name"], {"monthly_fee_eur": r["monthly_fee_eur"]})
            edges += [{"source": lin, "target": f"cel:{cel}", "type": "SERVED_BY"},
                      {"source": cli, "target": lin, "type": "OWNS"},
                      {"source": lin, "target": pla, "type": "SUBSCRIBES_TO"}]

        others = sql(w, wh, f"""
            SELECT incident_id, start_time, duration_min, affected_customers, cause, incident_type,
                   (NOT is_planned_maintenance AND (affected_customers >= 1000 OR duration_min > 240)) AS is_critical
            FROM ontology_demo.network.fact_network_incidents
            WHERE cell_id = '{cel}' AND year(start_time) = 2025 AND incident_id <> '{iid}'
            ORDER BY start_time LIMIT 6""")
        for o in others:
            oid = f"inc:{o['incident_id']}"
            add(oid, "Incident", o["incident_id"], {
                "start_time": o["start_time"][:16].replace("T", " "), "duration_min": o["duration_min"],
                "affected_customers_network": o["affected_customers"], "cause": o["cause"], "incident_type": o["incident_type"],
                "critical": "yes (Ontology rule)" if o["is_critical"] == "true" else "no", "secondary": "true"})
            edges.append({"source": oid, "target": f"cel:{cel}", "type": "AFFECTS"})

        n_rec = int(sql(w, wh, f"SELECT count(*) AS n FROM ontology_demo.network.fact_network_incidents WHERE cell_id = '{cel}' AND year(start_time) = 2025")[0]["n"])
        impacto = sql(w, wh, SQL_TEMPLATE.format(id=iid))
        incidents.append({
            "id": iid, "province": t["province"], "technology": t["technology"], "cell": cel,
            "start": t["start_time"][:16].replace("T", " "), "duration_min": int(t["duration_min"]),
            "affected_customers_network": int(t["affected_customers"]), "cause": t["cause"],
            "lines": int(t["identified_lines"]), "customers": int(t["identified_customers"]),
            "enterprise": int(t["enterprise_customers"]), "revenue": float(t["monthly_service_revenue_eur"]),
            "recurrence_2025": n_rec,
            "impact": [{"customer_id": r["customer_id"], "segment": r["segment"], "lines": int(r["affected_lines"]),
                        "revenue": float(r["monthly_service_revenue_eur"])} for r in impacto],
            "sql": SQL_TEMPLATE.format(id=iid), "cypher": CYPHER.replace("$id", f"'inc:{iid}'"),
            "nodes": list(nodes.values()), "edges": edges,
        })
        print(f"  {iid} {t['province']}: {len(nodes)} nodes, {len(edges)} edges, {t['enterprise_customers']} enterprise")

    out = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "workspace": host,
        "schema": "ontology_demo.graph",
        "size": {r["k"]: int(r["n"]) for r in sizes},
        "totals_2025": {"critical_incidents": int(totals["incidents"]), "enterprise_customers": int(totals["enterprise_customers"] or 0),
                        "service_revenue_monthly_eur": float(totals["revenue"] or 0)},
        "rule": {"page": "Critical incident (Unity Ontology Demo)",
                 "text": "Not planned and (at least 1,000 affected customers or duration above 4 h)"},
        "links": {"schema": f"{host}/explore/data/ontology_demo/graph",
                  "function": f"{host}/explore/data/functions/ontology_demo/graph/incident_impact"},
        "incidents": incidents,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    # Never commit workspace ids or hosts: see scripts/anonymize_snapshot.py.
    out = anonymize(out, host)
    json.dump(out, open(OUT, "w"), ensure_ascii=False, indent=1)
    print(f"OK {OUT}: {len(incidents)} incidents")


if __name__ == "__main__":
    main()
