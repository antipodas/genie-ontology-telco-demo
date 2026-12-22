#!/usr/bin/env python3
"""
Builds the knowledge graph SNAPSHOT of Viewo Telecom for the app
"Viewo Telecom · Ontology Explorer" (our own explorer, NOT the Ontology Manager).

Reads from the real workspace APIs:
  - Domains / subdomains          GET /api/2.0/domains
  - Pages                         GET /api/2.0/knowledge/pages
  - Tables, views, metric views   system.information_schema (+ certification and domain tags)
  - Dashboard, notebooks, queries, Genie Agents (+ their certification tags)
  - Certified KPIs (2025 value) queried from the metric views
Relations are derived from the definitions (metric view YAML, dashboard SQL, queries and
notebooks, Genie Agent sources, tables cited in the Pages) and from Unity Catalog lineage
(system.access.table_lineage) when it is already available.

Usage: python3 scripts/build_graph.py --profile <profile>
Output: app/ontology-explorer/client/public/graph.json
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
ROOT = "Unity Ontology Demo"
BASE = "/Workspace/Shared/Unity Ontology Demo"
OUT = "app/ontology-explorer/client/public/graph.json"
REF = re.compile(r"\bontology_demo\.([a-z_]+)\.([a-z_]+)\b")
# Data pipeline lineage (sql/02 and sql/04): target table <- source tables
PIPELINE = {
    "customers.dim_customer": ["reference.dim_province"],
    "customers.dim_line": ["customers.dim_customer"],
    "customers.fact_monthly_base": ["customers.dim_line", "customers.dim_customer"],
    "finance.fact_monthly_billing": ["customers.fact_monthly_base", "customers.dim_plan", "customers.dim_line"],
    "legacy.sap_bw_billing": ["finance.fact_monthly_billing"],
    "network.dim_cell": ["reference.dim_province"],
    "network.agg_daily_availability": ["network.fact_network_incidents", "network.dim_cell"],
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
                add_edge(f"uc:{s}.{n}", f"uc:{key}", "feeds")
    for dst, srcs in PIPELINE.items():
        for s in srcs:
            add_edge(f"uc:{s}", f"uc:{dst}", "feeds")
    try:  # real UC lineage, if it already exists
        for r in sql(w, wh, f"""SELECT DISTINCT source_table_full_name s, target_table_full_name t FROM system.access.table_lineage
                                WHERE source_table_catalog = '{CATALOG}' AND target_table_catalog = '{CATALOG}' AND target_table_full_name IS NOT NULL"""):
            add_edge("uc:" + r["s"].split(".", 1)[1], "uc:" + r["t"].split(".", 1)[1], "feeds")
    except Exception as e:
        print("  (no system lineage yet)", str(e)[:80])

    # ---------------- Certified KPIs (2025 value)
    kpis = {
        "finance.mv_revenue": [("ARPU", "MEASURE(`ARPU`)", "eur"), ("Service revenue", "MEASURE(`Service revenue`)", "eur_m"),
                               ("Total revenue", "MEASURE(`Total revenue`)", "eur_m")],
        "customers.mv_churn": [("Churn rate", "MEASURE(`Churn rate`)", "pct"), ("Voluntary disconnections", "MEASURE(`Voluntary disconnections`)", "int")],
        "customers.mv_nps": [("NPS", "MEASURE(`NPS`)", "num1"), ("Surveys", "MEASURE(`Surveys`)", "int")],
        "network.mv_network_availability": [("Network availability", "MEASURE(`Network availability`)", "pct4")],
    }
    for a_ in assets:
        mv = a_["full_name"].split(".", 1)[1]
        if mv in kpis:
            sel = ", ".join(f"{e} AS m{i}" for i, (_, e, _) in enumerate(kpis[mv]))
            row = sql(w, wh, f"SELECT {sel} FROM {a_['full_name']} WHERE `Year` = 2025")[0]
            a_["kpis"] = [{"name": n, "value": float(row[f"m{i}"]), "format": f, "period": "2025"} for i, (n, _, f) in enumerate(kpis[mv])]

    # ---------------- Dashboard
    did = open("dashboard/dashboard_id.txt").read().strip()
    dash = w.lakeview.get(did)
    ser = json.loads(dash.serialized_dashboard)
    dtext = " ".join("".join(ds.get("queryLines", [])) for ds in ser.get("datasets", []))
    dtext = re.sub(r"\b(finance|customers|network)\.(mv_[a-z_]+)", rf"{CATALOG}.\1.\2", dtext)
    tg = entity_tags(a.profile, "dashboards", did)
    assets.append({"id": f"dash:{did}", "type": "dashboard", "name": dash.display_name, "domain": ROOT,
                   "certification": tg.get("system.certification_status"),
                   "description": "Published AI/BI executive dashboard: ARPU, churn, NPS, network availability and audiovisual levy.",
                   "url": f"{host}/sql/dashboardsv3/{did}/published{o}"})
    for r_ in refs(dtext):
        add_edge(f"uc:{r_}", f"dash:{did}", "consumes")

    # ---------------- Notebooks
    nb_dom = {"Finance": f"{ROOT}/Finance", "Customers": f"{ROOT}/Customers", "Network": f"{ROOT}/Network", "Marketing": f"{ROOT}/Customers"}
    for sub in nb_dom:
        for obj in w.workspace.list(f"{BASE}/{sub}"):
            src = base64.b64decode(w.workspace.export(obj.path, format=ExportFormat.SOURCE).content).decode("utf-8")
            title = next((l.replace("-- MAGIC # ", "") for l in src.splitlines() if l.startswith("-- MAGIC # ")), obj.path.split("/")[-1])
            tg = entity_tags(a.profile, "notebooks", str(obj.object_id))
            nid = f"nb:{obj.object_id}"
            assets.append({"id": nid, "type": "notebook", "name": obj.path.split("/")[-1], "title": title, "domain": nb_dom[sub],
                           "certification": tg.get("system.certification_status"),
                           "description": "Business notebook: source of LEARNED knowledge (Unity Ontology extracts snippets from here).",
                           "url": f"{host}/editor/notebooks/{obj.object_id}{o}"})
            for r_ in refs(src):
                add_edge(f"uc:{r_}", nid, "documents")

    # ---------------- Saved queries
    qdom = {"finance": f"{ROOT}/Finance", "levy": f"{ROOT}/Finance", "commercial": f"{ROOT}/Customers",
            "experience": f"{ROOT}/Customers", "noc": f"{ROOT}/Network"}
    for q in w.queries.list():
        if not (q.display_name or "").startswith(f"{ROOT} ·"):
            continue
        dom = next((v for k, v in qdom.items() if k in q.display_name.lower()), ROOT)
        qid = f"q:{q.id}"
        assets.append({"id": qid, "type": "query", "name": q.display_name.replace(f"{ROOT} · ", ""), "domain": dom,
                       "certification": None, "description": q.description or "", "url": f"{host}/sql/editor/{q.id}{o}"})
        for r_ in refs(q.query_text):
            add_edge(f"uc:{r_}", qid, "consumes")

    # ---------------- Genie Agents
    sids = json.load(open("genie/space_ids.json"))
    gdom = {"A": ROOT, "A2": ROOT, "B": ROOT, "C": f"{ROOT}/Network"}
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
            add_edge("uc:" + t["identifier"].split(".", 1)[1], gid, "consumes")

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
            add_edge(node, f"uc:{r_}", "defines")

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
    print(f"OK {OUT}: {len(domains)} domains, {len(assets)} assets, {len(out_pages)} pages, {len(edges)} relations")


if __name__ == "__main__":
    main()
