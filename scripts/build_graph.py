#!/usr/bin/env python3
"""
Genera la INSTANTÁNEA del grafo de conocimiento de Viewo Telecom para la app
"Genie Ontology Demo · Ontology Explorer" (desarrollo propio, NO es el Ontology Manager).

Lee de las APIs reales del workspace:
  - Domains / subdomains          GET /api/2.0/domains
  - Pages                         GET /api/2.0/knowledge/pages
  - Tablas, vistas, metric views  system.information_schema (+ tags de certificación y dominio)
  - Dashboard, notebooks, queries, Genie Agents (+ sus tags de certificación)
  - KPIs certificados (valor 2025) consultando las metric views
Relaciones: se derivan de las definiciones (YAML de metric views, SQL del dashboard,
queries y notebooks, fuentes de los Genie Agents, tablas citadas en las Pages) y del
linaje de Unity Catalog (system.access.table_lineage) cuando ya está disponible.

Uso: python3 scripts/build_graph.py --profile <perfil>
Salida: app/genie-ontology-explorer/client/public/graph.json
"""
import argparse
import base64
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from anonymize_snapshot import anonymize  # noqa: E402
import os
import re
import subprocess
import time

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import StatementState
from databricks.sdk.service.workspace import ExportFormat

CATALOG = "ontology_demo"
ROOT = "Genie Ontology Demo"
BASE = "/Workspace/Shared/Ontology Demo - Genie Ontology"
OUT = "app/genie-ontology-explorer/client/public/graph.json"
REF = re.compile(r"\bviewo\.([a-z_]+)\.([a-z_]+)\b")
# Linaje del pipeline de datos (sql/02 y sql/04): tabla destino <- tablas origen
PIPELINE = {
    "clientes.dim_cliente": ["referencia.dim_provincia"],
    "clientes.dim_linea": ["clientes.dim_cliente"],
    "clientes.fact_parque_mensual": ["clientes.dim_linea", "clientes.dim_cliente"],
    "finanzas.fact_facturacion_mensual": ["clientes.fact_parque_mensual", "clientes.dim_tarifa", "clientes.dim_linea"],
    "legacy.facturacion_sap_bw": ["finanzas.fact_facturacion_mensual"],
    "red.dim_celda": ["referencia.dim_provincia"],
    "red.agg_disponibilidad_diaria": ["red.fact_incidencias_red", "red.dim_celda"],
}


def sql(w, wh, q):
    r = w.statement_execution.execute_statement(statement=q, warehouse_id=wh, wait_timeout="50s")
    while r.status.state in (StatementState.PENDING, StatementState.RUNNING):
        time.sleep(2)
        r = w.statement_execution.get_statement(r.statement_id)
    if r.status.state != StatementState.SUCCEEDED:
        raise RuntimeError(f"{q[:120]} -> {r.status.error.message if r.status.error else r.status.state}")
    cols = [c.name for c in r.manifest.schema.columns]
    return [dict(zip(cols, row)) for row in (r.result.data_array or [])]


def entity_tags(profile, etype, eid):
    out = subprocess.run(["databricks", "workspace-entity-tag-assignments", "list-tag-assignments", etype, eid,
                          "--profile", profile, "-o", "json"], capture_output=True, text=True)
    try:
        return {t["tag_key"]: t.get("tag_value", "") for t in json.loads(out.stdout or "[]")}
    except json.JSONDecodeError:
        return {}


def refs(text):
    return sorted({f"{s}.{t}" for s, t in REF.findall(text or "")})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", required=True)
    a = ap.parse_args()
    w = WorkspaceClient(profile=a.profile)
    wh = [x for x in w.warehouses.list()][0].id
    host = w.config.host.rstrip("/")
    wsid = str(w.get_workspace_id())
    o = f"?o={wsid}"

    # ---------------- Domains
    doms = [d for d in w.api_client.do("GET", "/api/2.0/domains").get("domains", [])
            if d["tag_key"] == ROOT or d["tag_key"].startswith(ROOT + "/")]
    domains = [{"id": d["tag_key"], "domain_id": d["domain_id"], "name": d["tag_key"].split("/")[-1],
                "parent": "/".join(d["tag_key"].split("/")[:-1]) or None,
                "subtitle": d.get("subtitle", ""), "description": d.get("description", "")} for d in doms]
    dom_by_uid = {d["domain_id"]: d["id"] for d in domains}

    # ---------------- UC assets
    schema_dom = {r["schema_name"]: r["tag_name"] for r in sql(w, wh,
        f"SELECT schema_name, tag_name FROM system.information_schema.schema_tags WHERE catalog_name = '{CATALOG}' AND tag_name LIKE '{ROOT}%'")}
    schema_owner = {r["schema_name"]: r["comment"] for r in sql(w, wh,
        f"SELECT schema_name, comment FROM system.information_schema.schemata WHERE catalog_name = '{CATALOG}'")}
    cert = {f"{r['schema_name']}.{r['table_name']}": r["tag_value"] for r in sql(w, wh,
        f"SELECT schema_name, table_name, tag_value FROM system.information_schema.table_tags WHERE catalog_name = '{CATALOG}' AND tag_name = 'system.certification_status'")}
    tables = sql(w, wh, f"SELECT table_schema, table_name, table_type, comment FROM system.information_schema.tables WHERE table_catalog = '{CATALOG}' AND table_schema <> 'information_schema'")
    views = {f"{r['table_schema']}.{r['table_name']}": r["view_definition"] for r in sql(w, wh,
        f"SELECT table_schema, table_name, view_definition FROM system.information_schema.views WHERE table_catalog = '{CATALOG}'")}
    ncols = {f"{r['table_schema']}.{r['table_name']}": int(r["n"]) for r in sql(w, wh,
        f"SELECT table_schema, table_name, count(*) n FROM system.information_schema.columns WHERE table_catalog = '{CATALOG}' GROUP BY ALL")}

    assets, edges = [], []

    def add_edge(src, dst, kind):
        if src != dst and {"source": src, "target": dst, "kind": kind} not in edges:
            edges.append({"source": src, "target": dst, "kind": kind})

    for t in tables:
        key = f"{t['table_schema']}.{t['table_name']}"
        kind = "metric_view" if t["table_type"] == "METRIC_VIEW" else ("view" if "VIEW" in t["table_type"] else "table")
        rows = None
        if kind == "table":
            rows = int(sql(w, wh, f"SELECT count(*) n FROM {CATALOG}.{key}")[0]["n"])
        assets.append({"id": f"uc:{key}", "type": kind, "name": t["table_name"], "full_name": f"{CATALOG}.{key}",
                       "schema": t["table_schema"], "domain": schema_dom.get(t["table_schema"], ROOT),
                       "certification": cert.get(key), "description": t["comment"] or "",
                       "rows": rows, "columns": ncols.get(key),
                       "url": f"{host}/explore/data/{CATALOG}/{t['table_schema']}/{t['table_name']}{o}"})
        if kind == "metric_view":
            for s, n in REF.findall(views.get(key, "")):
                add_edge(f"uc:{s}.{n}", f"uc:{key}", "alimenta")
    for dst, srcs in PIPELINE.items():
        for s in srcs:
            add_edge(f"uc:{s}", f"uc:{dst}", "alimenta")
    try:  # linaje real de UC si ya existe
        for r in sql(w, wh, f"""SELECT DISTINCT source_table_full_name s, target_table_full_name t FROM system.access.table_lineage
                                WHERE source_table_catalog = '{CATALOG}' AND target_table_catalog = '{CATALOG}' AND target_table_full_name IS NOT NULL"""):
            add_edge("uc:" + r["s"].split(".", 1)[1], "uc:" + r["t"].split(".", 1)[1], "alimenta")
    except Exception as e:
        print("  (sin linaje de sistema todavía)", str(e)[:80])

    # ---------------- KPIs certificados (valor 2025)
    kpis = {
        "finanzas.mv_ingresos": [("ARPU", "MEASURE(`ARPU`)", "eur"), ("Ingresos de servicio", "MEASURE(`Ingresos de servicio`)", "eur_m"),
                                 ("Ingresos totales", "MEASURE(`Ingresos totales`)", "eur_m")],
        "clientes.mv_churn": [("Tasa de churn", "MEASURE(`Tasa de churn`)", "pct"), ("Bajas voluntarias", "MEASURE(`Bajas voluntarias`)", "int")],
        "clientes.mv_nps": [("NPS", "MEASURE(`NPS`)", "num1"), ("Encuestas", "MEASURE(`Encuestas`)", "int")],
        "red.mv_disponibilidad_red": [("Disponibilidad de red", "MEASURE(`Disponibilidad de red`)", "pct4")],
    }
    for a_ in assets:
        mv = a_["full_name"].split(".", 1)[1]
        if mv in kpis:
            sel = ", ".join(f"{e} AS m{i}" for i, (_, e, _) in enumerate(kpis[mv]))
            row = sql(w, wh, f"SELECT {sel} FROM {a_['full_name']} WHERE `Año` = 2025")[0]
            a_["kpis"] = [{"name": n, "value": float(row[f"m{i}"]), "format": f, "period": "2025"} for i, (n, _, f) in enumerate(kpis[mv])]

    # ---------------- Dashboard
    did = open("dashboard/dashboard_id.txt").read().strip()
    dash = w.lakeview.get(did)
    ser = json.loads(dash.serialized_dashboard)
    dtext = " ".join("".join(ds.get("queryLines", [])) for ds in ser.get("datasets", []))
    dtext = re.sub(r"\b(finanzas|clientes|red)\.(mv_[a-z_]+)", rf"{CATALOG}.\1.\2", dtext)
    tg = entity_tags(a.profile, "dashboards", did)
    assets.append({"id": f"dash:{did}", "type": "dashboard", "name": dash.display_name, "domain": ROOT,
                   "certification": tg.get("system.certification_status"), "description": "Cuadro de mando AI/BI publicado para Dirección: ARPU, churn, NPS, disponibilidad y aportación audiovisual.",
                   "url": f"{host}/sql/dashboardsv3/{did}/published{o}"})
    for r_ in refs(dtext):
        add_edge(f"uc:{r_}", f"dash:{did}", "consume")

    # ---------------- Notebooks
    nb_dom = {"Finanzas": f"{ROOT}/Finanzas", "Clientes": f"{ROOT}/Clientes", "Red": f"{ROOT}/Red", "Marketing": f"{ROOT}/Clientes"}
    for sub in nb_dom:
        for obj in w.workspace.list(f"{BASE}/{sub}"):
            src = base64.b64decode(w.workspace.export(obj.path, format=ExportFormat.SOURCE).content).decode("utf-8")
            title = next((l.replace("-- MAGIC # ", "") for l in src.splitlines() if l.startswith("-- MAGIC # ")), obj.path.split("/")[-1])
            tg = entity_tags(a.profile, "notebooks", str(obj.object_id))
            nid = f"nb:{obj.object_id}"
            assets.append({"id": nid, "type": "notebook", "name": obj.path.split("/")[-1], "title": title, "domain": nb_dom[sub],
                           "certification": tg.get("system.certification_status"),
                           "description": "Notebook de negocio: fuente de conocimiento APRENDIDO (Genie Ontology extrae snippets de aquí).",
                           "url": f"{host}/editor/notebooks/{obj.object_id}{o}"})
            for r_ in refs(src):
                add_edge(f"uc:{r_}", nid, "documenta")

    # ---------------- Queries guardadas
    qdom = {"Finanzas": f"{ROOT}/Finanzas", "Aportación": f"{ROOT}/Finanzas", "Comercial": f"{ROOT}/Clientes", "Experiencia": f"{ROOT}/Clientes", "NOC": f"{ROOT}/Red"}
    for q in w.queries.list():
        if not (q.display_name or "").startswith(f"{ROOT} ·"):
            continue
        dom = next((v for k, v in qdom.items() if k in q.display_name), ROOT)
        qid = f"q:{q.id}"
        assets.append({"id": qid, "type": "query", "name": q.display_name.replace(f"{ROOT} · ", ""), "domain": dom,
                       "certification": None, "description": q.description or "", "url": f"{host}/sql/editor/{q.id}{o}"})
        for r_ in refs(q.query_text):
            add_edge(f"uc:{r_}", qid, "consume")

    # ---------------- Genie Agents
    sids = json.load(open("genie/space_ids.json"))
    gdom = {"A": ROOT, "B": ROOT, "C": f"{ROOT}/Red"}
    for k, sid in sids.items():
        sp = w.api_client.do("GET", f"/api/2.0/genie/spaces/{sid}", query={"include_serialized_space": "true"})
        ser_s = json.loads(sp["serialized_space"])
        tg = entity_tags(a.profile, "geniespaces", sid)
        gid = f"genie:{sid}"
        assets.append({"id": gid, "type": "genie_agent", "name": sp["title"], "domain": gdom[k],
                       "certification": tg.get("system.certification_status"), "description": sp.get("description", ""),
                       "benchmarks": len(ser_s.get("benchmarks", {}).get("questions", [])),
                       "url": f"{host}/genie/rooms/{sid}{o}"})
        for t in ser_s["data_sources"].get("tables", []) + ser_s["data_sources"].get("metric_views", []):
            add_edge("uc:" + t["identifier"].split(".", 1)[1], gid, "consume")

    # ---------------- Pages
    pages, tok = [], None
    while True:
        r = w.api_client.do("GET", "/api/2.0/knowledge/pages", query={"page_token": tok} if tok else None)
        pages += r.get("pages", [])
        tok = r.get("next_page_token")
        if not tok:
            break
    out_pages = []
    for p in pages:
        duid = p.get("domain", "").split("/")[-1]
        if duid not in dom_by_uid:
            continue
        pid = p["name"].split("/")[1]
        full = w.api_client.do("GET", f"/api/2.0/knowledge/pages/{pid}")
        node = f"page:{pid}"
        out_pages.append({"id": node, "type": "page", "name": full["display_name"], "domain": dom_by_uid[duid],
                          "description": full.get("description", ""), "synonyms": full.get("synonyms", []),
                          "body": full.get("body", ""), "state": full.get("state"),
                          "url": f"{host}/one/discover/pages/{pid}{o}"})
        for r_ in refs(full.get("body", "")):
            add_edge(node, f"uc:{r_}", "define")

    ids = {x["id"] for x in assets} | {x["id"] for x in out_pages}
    edges = [e for e in edges if e["source"] in ids and e["target"] in ids]
    graph = {
        "generated_at": dt.datetime.now().astimezone().isoformat(timespec="minutes"),
        "workspace": host, "catalog": CATALOG, "root": ROOT,
        "domains": domains, "assets": assets, "pages": out_pages, "edges": edges,
        "owners": {k: v for k, v in schema_owner.items() if k != "information_schema"},
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    # Never commit workspace ids or hosts: see scripts/anonymize_snapshot.py.
    graph = anonymize(graph, host)
    json.dump(graph, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"OK {OUT}: {len(domains)} dominios, {len(assets)} activos, {len(out_pages)} pages, {len(edges)} relaciones")


if __name__ == "__main__":
    main()
