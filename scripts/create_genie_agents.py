#!/usr/bin/env python3
"""
Creates (or updates) the 4 Genie Agents (formerly "Genie Spaces") for the demo:

  A)  "Unity Ontology Demo · A · Baseline (raw tables, no context)"   -> raw tables, ZERO context. "What any agent would do".
  A2) "Unity Ontology Demo · A2 · Rules as text (no metric views)"    -> same raw tables + business rules written as instructions.
  B)  "Unity Ontology Demo · B · Finance and Customers (curated)"     -> curated: certified metric views, synonyms, examples.
  C)  "Unity Ontology Demo · C · Network (curated)"                   -> curated for the Network domain (one agent per domain).

A, A2 and B share EXACTLY the same benchmarks -> we compare their accuracy
(how much each layer adds: nothing, rules as text, certified definition).

Uses the Genie Agents API (/api/2.0/genie/agents, with a structured `definition`).
The specs are written in the serialized_space v2 format and to_definition()
converts them; the conversion has been checked against the one the service itself produces.
With --legacy-api it uses the old API (/api/2.0/genie/spaces + serialized_space).

Usage: python3 scripts/create_genie_agents.py --profile <profile> [--legacy-api]
Saves the IDs in genie/space_ids.json and the definitions in genie/agent_<X>.json
"""
import argparse
import json
import os
import uuid

from databricks.sdk import WorkspaceClient

PARENT = "/Workspace/Shared/Unity Ontology Demo/Genie Agents"
NS = uuid.UUID("6f1c6a1e-0000-4000-8000-0000000ab001")


def hid(*parts):
    return uuid.uuid5(NS, "|".join(parts)).hex


# ---------------------------------------------------------------- benchmarks
BENCH_FIN_CUST = [
    ("What was Viewo Telecom's ARPU in 2024?",
     "SELECT MEASURE(`ARPU`) AS arpu FROM ontology_demo.finance.mv_revenue WHERE `Year` = 2024"),
    ("Give me the ARPU for fiscal year 2025",
     "SELECT MEASURE(`ARPU`) AS arpu FROM ontology_demo.finance.mv_revenue WHERE `Year` = 2025"),
    ("What was the ARPU for Fiber in 2025?",
     "SELECT MEASURE(`ARPU`) AS arpu FROM ontology_demo.finance.mv_revenue WHERE `Year` = 2025 AND `Line type` = 'Fiber'"),
    ("ARPU by customer segment in 2025",
     "SELECT `Segment`, MEASURE(`ARPU`) AS arpu FROM ontology_demo.finance.mv_revenue WHERE `Year` = 2025 GROUP BY ALL ORDER BY arpu DESC"),
    ("What was the ARPU in 1Q25?",
     "SELECT MEASURE(`ARPU`) AS arpu FROM ontology_demo.finance.mv_revenue WHERE `Reporting quarter` = '1Q25'"),
    ("What was service revenue in 2025?",
     "SELECT MEASURE(`Service revenue`) AS service_revenue FROM ontology_demo.finance.mv_revenue WHERE `Year` = 2025"),
    ("How much did Viewo Telecom bill in total, excluding VAT, in 2024?",
     "SELECT MEASURE(`Total revenue`) AS total_revenue FROM ontology_demo.finance.mv_revenue WHERE `Year` = 2024"),
    ("What Audiovisual Fund contribution did Finance plan for 2024?",
     "SELECT MEASURE(`Service revenue`) * 0.009 AS contribution_eur FROM ontology_demo.finance.mv_revenue WHERE `Year` = 2024"),
    ("What was the average monthly churn rate in 2025?",
     "SELECT MEASURE(`Churn rate`) AS churn FROM ontology_demo.customers.mv_churn WHERE `Year` = 2025"),
    ("What was the average monthly churn in fiscal 2024?",
     "SELECT MEASURE(`Churn rate`) AS churn FROM ontology_demo.customers.mv_churn WHERE `Year` = 2024"),
    ("How many disconnections that count as churn were there in 2024?",
     "SELECT MEASURE(`Voluntary disconnections`) AS disconnections FROM ontology_demo.customers.mv_churn WHERE `Year` = 2024"),
    ("How many non-payment disconnections were there in 2025?",
     "SELECT MEASURE(`Non-payment disconnections`) AS non_payment_disconnections FROM ontology_demo.customers.mv_churn WHERE `Year` = 2025"),
    ("Which operator took the most lines through porting in 2025?",
     "SELECT `Destination operator`, MEASURE(`Voluntary disconnections`) AS lines FROM ontology_demo.customers.mv_churn WHERE `Year` = 2025 AND `Disconnection reason` = 'PORT_OUT' AND `Destination operator` IS NOT NULL GROUP BY ALL ORDER BY lines DESC LIMIT 1"),
    ("What was Viewo Telecom's NPS in 2025?",
     "SELECT MEASURE(`NPS`) AS nps FROM ontology_demo.customers.mv_nps WHERE `Year` = 2025"),
    ("Which survey channel had the worst NPS in 2025?",
     "SELECT `Survey channel`, MEASURE(`NPS`) AS nps FROM ontology_demo.customers.mv_nps WHERE `Year` = 2025 GROUP BY ALL ORDER BY nps ASC LIMIT 1"),
]

BENCH_NETWORK = [
    ("What was network availability in 2025?",
     "SELECT MEASURE(`Network availability`) AS availability FROM ontology_demo.network.mv_network_availability WHERE `Year` = 2025"),
    ("Which region had the worst network availability in 2025?",
     "SELECT `Region`, MEASURE(`Network availability`) AS availability FROM ontology_demo.network.mv_network_availability WHERE `Year` = 2025 GROUP BY ALL ORDER BY availability ASC LIMIT 1"),
    ("How many critical incidents were there in 2025?",
     "SELECT count(*) AS critical FROM ontology_demo.network.fact_network_incidents WHERE year(start_time) = 2025 AND NOT is_planned_maintenance AND (affected_customers >= 1000 OR duration_min > 240)"),
    ("What was network availability in 2024?",
     "SELECT MEASURE(`Network availability`) AS availability FROM ontology_demo.network.mv_network_availability WHERE `Year` = 2024"),
    ("Which technology had the worst availability in 2025?",
     "SELECT `Technology`, MEASURE(`Network availability`) AS availability FROM ontology_demo.network.mv_network_availability WHERE `Year` = 2025 GROUP BY ALL ORDER BY availability ASC LIMIT 1"),
    ("Which province had the most critical incidents in 2025?",
     "SELECT c.province, count(*) AS critical FROM ontology_demo.network.fact_network_incidents i JOIN ontology_demo.network.dim_cell c USING (cell_id) WHERE year(i.start_time) = 2025 AND NOT i.is_planned_maintenance AND (i.affected_customers >= 1000 OR i.duration_min > 240) GROUP BY ALL ORDER BY critical DESC LIMIT 1"),
    ("What was the most frequent cause of critical incidents in 2025?",
     "SELECT cause, count(*) AS critical FROM ontology_demo.network.fact_network_incidents WHERE year(start_time) = 2025 AND NOT is_planned_maintenance AND (affected_customers >= 1000 OR duration_min > 240) GROUP BY ALL ORDER BY critical DESC LIMIT 1"),
    ("How many minutes of unplanned outage were there in 2025?",
     "SELECT sum(duration_min) AS minutes FROM ontology_demo.network.fact_network_incidents WHERE year(start_time) = 2025 AND incident_type = 'FULL_OUTAGE' AND NOT is_planned_maintenance"),
    ("How many planned maintenance incidents were there in 2025?",
     "SELECT count(*) AS planned FROM ontology_demo.network.fact_network_incidents WHERE year(start_time) = 2025 AND is_planned_maintenance"),
    ("How many 5G cells (NSA and SA) does the network have?",
     "SELECT count(*) AS cells FROM ontology_demo.network.dim_cell WHERE technology IN ('5G NSA', '5G SA')"),
]


def benchmarks(items, prefix):
    qs = [{"id": hid(prefix, "bench", q), "question": [q], "answer": [{"format": "SQL", "content": [s]}]} for q, s in items]
    return {"questions": sorted(qs, key=lambda x: x["id"])}


def sample_questions(qs, prefix):
    return sorted([{"id": hid(prefix, "sq", q), "question": [q]} for q in qs], key=lambda x: x["id"])


def cc(name, desc=None, syn=None, match=False, exclude=False):
    d = {"column_name": name}
    if desc:
        d["description"] = [desc]
    if syn:
        d["synonyms"] = syn
    if match:
        d["enable_format_assistance"] = True
        d["enable_entity_matching"] = True
    if exclude:
        d["exclude"] = True
    return d


# ---------------------------------------------------------------- A) baseline
def space_baseline():
    tables = ["ontology_demo.customers.dim_customer", "ontology_demo.customers.dim_line", "ontology_demo.customers.fact_nps_surveys",
              "ontology_demo.customers.fact_monthly_base", "ontology_demo.finance.fact_monthly_billing",
              "ontology_demo.finance.ref_regulatory_levies", "ontology_demo.legacy.sap_bw_billing"]
    return {
        "title": "Unity Ontology Demo · A · Baseline (raw tables, no context)",
        "description": "DEMO BASELINE: raw Viewo Telecom tables WITHOUT metric views, instructions, examples or synonyms. Used to compare against the curated agent.",
        "serialized": {
            "version": 2,
            "config": {"sample_questions": sample_questions(["What was the ARPU in 2024?", "What was the monthly churn in 2025?"], "A")},
            "data_sources": {"tables": [{"identifier": t} for t in sorted(tables)]},
            "benchmarks": benchmarks(BENCH_FIN_CUST, "A"),
        },
    }


# ---------------------------------------------------------------- A2) rules as text
# Same raw tables as A, but with the business rules written as instructions
# (what most teams do first). No metric views or example SQL.
# Answers "isn't it enough to document the rules?": measures how much the text adds
# compared with the certified definition (B).
TEXT_A2 = """## VIEWO TELECOM BUSINESS RULES (official definitions)
- Fiscal year = calendar year. 1Q25 = January-March 2025, 2Q25 = April-June 2025, etc.
- Internal accounts: customers with segment 'Internal' (customer_id starts with TST-). Excluded from ALL KPIs.
- Service revenue = charge types SERVICE_FEE, ADDITIONAL_USAGE and ROAMING. Excludes DEVICE_SALE, ACTIVATION_FEE and EARLY_TERMINATION_FEE. Amounts exclude VAT.
- Total revenue = all charge types in fact_monthly_billing, excluding VAT.
- ARPU = service revenue excluding M2M/IoT lines / number of billed lines per month (distinct line_id per month, excluding M2M/IoT). For a year, monthly weighted average.
- Official monthly churn = voluntary disconnections (PORT_OUT + VOLUNTARY_CANCELLATION) / lines active at the start of the month, excluding M2M/IoT and internal accounts. NON_PAYMENT, PREPAID_TO_POSTPAID and OWNER_CHANGE are not churn.
- NPS = % promoters (9-10) minus % detractors (0-6), on a scale from -100 to 100. It is not the average score.
- Planned Audiovisual Fund levy = service revenue x 0.90 % (2024), 1.20 % (2025), 1.50 % (2026). ref_regulatory_levies only stores the current rate.
- Table legacy.sap_bw_billing is DEPRECATED (amounts include VAT and one month is loaded twice). Do not use it.
- Answer in English."""


def space_rules_as_text():
    spec = space_baseline()
    spec["title"] = "Unity Ontology Demo · A2 · Rules as text (no metric views)"
    spec["description"] = ("Same raw tables as A, with Viewo Telecom's business rules written as instructions. "
                           "No metric views or examples. Measures how much documenting in text adds versus a certified definition.")
    ser = spec["serialized"]
    ser["config"]["sample_questions"] = sample_questions(["What was the ARPU in 2024?", "What was the monthly churn in 2025?"], "A2")
    ser["instructions"] = {"text_instructions": [{"id": hid("A2", "txt"), "content": [TEXT_A2]}]}
    ser["benchmarks"] = benchmarks(BENCH_FIN_CUST, "A2")
    return spec


# ---------------------------------------------------------------- B) curated
TEXT_FIN_CUST = """## PURPOSE
- Answer management questions about revenue, ARPU, churn and NPS of Viewo Telecom (fictional operator).
- Users: Management committee, Finance and Commercial. Answer in English.

## DISAMBIGUATION
- "Year", "fiscal year" or "FY" = calendar year (January-December). "1Q25" = January-March 2025 (Reporting quarter dimension).
- "Churn" alone = official voluntary churn (Churn rate measure). If they ask for "total disconnections" or "involuntary churn", use those measures and clarify that they are not the official churn.
- "Revenue" alone in ARPU or rate questions = service revenue.

## DATA QUALITY NOTES
- ref_regulatory_levies.current_rate_pct only contains the current rate (2026). For earlier fiscal years use the snippet "Audiovisual Fund planning rate type".

## CONSTRAINTS
- Do not show individual customer identifiers (customer_id).

## Instructions you must follow when providing summaries
- Always state the year or period used.
- ARPU in euros with 2 decimals; churn as a percentage with 2 decimals; NPS with 1 decimal."""


def space_finance_customers():
    mvs = [
        {"identifier": "ontology_demo.customers.mv_churn", "column_configs": sorted([
            cc("Disconnection reason", match=True), cc("Destination operator", match=True), cc("Segment", match=True),
            cc("Line type", match=True), cc("Year", match=True)], key=lambda c: c["column_name"])},
        {"identifier": "ontology_demo.customers.mv_nps", "column_configs": sorted([
            cc("Survey channel", match=True), cc("Segment", match=True), cc("Year", match=True)], key=lambda c: c["column_name"])},
        {"identifier": "ontology_demo.finance.mv_revenue", "column_configs": sorted([
            cc("Charge type", match=True), cc("Segment", match=True), cc("Line type", match=True),
            cc("Region", match=True), cc("Province", match=True), cc("Year", match=True),
            cc("Reporting quarter", match=True)], key=lambda c: c["column_name"])},
    ]
    tables = [{"identifier": "ontology_demo.finance.ref_regulatory_levies", "column_configs": sorted([
        cc("current_rate_pct", desc="Rate in force TODAY (2026). Do NOT use for earlier fiscal years: see the planning rates."),
        cc("levy_code", match=True)], key=lambda c: c["column_name"])}]
    examples = [
        ("What is the ARPU by line type in 2025?",
         "SELECT `Line type`, MEASURE(`ARPU`) AS arpu FROM ontology_demo.finance.mv_revenue WHERE `Year` = 2025 GROUP BY ALL ORDER BY arpu DESC",
         "Pattern: certified measure by dimension and year."),
        ("Monthly evolution of voluntary churn",
         "SELECT `Month`, MEASURE(`Churn rate`) AS churn, MEASURE(`Voluntary disconnections`) AS voluntary_disconnections FROM ontology_demo.customers.mv_churn GROUP BY ALL ORDER BY `Month`",
         "Pattern: monthly time series."),
        ("How much is the Audiovisual Fund contribution per fiscal year according to the planning rates?",
         "SELECT `Year`, MEASURE(`Service revenue`) AS base, CASE `Year` WHEN 2024 THEN 0.009 WHEN 2025 THEN 0.012 ELSE 0.015 END AS rate, MEASURE(`Service revenue`) * CASE `Year` WHEN 2024 THEN 0.009 WHEN 2025 THEN 0.012 ELSE 0.015 END AS contribution_eur FROM ontology_demo.finance.mv_revenue GROUP BY ALL ORDER BY `Year`",
         "Pattern: apply each fiscal year's planning rate to service revenue."),
        ("Top 3 operators taking the most of our lines through porting",
         "SELECT `Destination operator`, MEASURE(`Voluntary disconnections`) AS lines FROM ontology_demo.customers.mv_churn WHERE `Disconnection reason` = 'PORT_OUT' AND `Destination operator` IS NOT NULL GROUP BY ALL ORDER BY lines DESC LIMIT 3",
         "Pattern: ranking."),
    ]
    snippets = {
        "expressions": [{"id": hid("B", "expr", "planning_rate"), "alias": "audiovisual_planning_rate",
                         "display_name": "Audiovisual Fund planning rate type",
                         "sql": ["CASE mv_revenue.`Year` WHEN 2024 THEN 0.009 WHEN 2025 THEN 0.012 ELSE 0.015 END"],
                         "synonyms": ["planned audiovisual levy", "planning rate", "planned rate type"]}],
    }
    return {
        "title": "Unity Ontology Demo · B · Finance and Customers (curated)",
        "description": "CURATED Viewo Telecom agent for management: revenue, ARPU, regulatory levies, customer base, churn and NPS. Uses ONLY certified metric views (finance.mv_revenue, customers.mv_churn, customers.mv_nps). Fiscal year = calendar year.",
        "serialized": {
            "version": 2,
            "config": {"sample_questions": sample_questions([
                "What was the 2025 ARPU by line type?",
                "How has voluntary churn evolved month by month?",
                "What Audiovisual Fund contribution did Finance plan for each fiscal year?",
                "Which channel has the worst NPS and how has it evolved?"], "B")},
            "data_sources": {"metric_views": sorted(mvs, key=lambda x: x["identifier"]), "tables": tables},
            "instructions": {
                "text_instructions": [{"id": hid("B", "txt"), "content": [TEXT_FIN_CUST]}],
                "example_question_sqls": sorted([{"id": hid("B", "ex", q), "question": [q], "sql": [s], "usage_guidance": [g]} for q, s, g in examples], key=lambda x: x["id"]),
                "sql_snippets": snippets,
            },
            "benchmarks": benchmarks(BENCH_FIN_CUST, "B"),
        },
    }


# ---------------------------------------------------------------- C) network
def space_network():
    return {
        "title": "Unity Ontology Demo · C · Network (curated)",
        "description": "CURATED agent for Viewo Telecom's Network domain: network availability (certified KPI) and incidents by cell, province and technology.",
        "serialized": {
            "version": 2,
            "config": {"sample_questions": sample_questions([
                "What was network availability by region in 2025?",
                "How many critical incidents were there by province in 2025?",
                "What are the main causes of unplanned outages?",
                "Which Enterprise customers were affected by incident INC-003662?"], "C")},
            "data_sources": {
                "metric_views": [{"identifier": "ontology_demo.network.mv_network_availability", "column_configs": sorted([
                    cc("Region", match=True), cc("Province", match=True), cc("Technology", match=True)], key=lambda c: c["column_name"])}],
                "tables": [
                    # instance knowledge graph (sql/05): business impact of critical incidents
                    {"identifier": "ontology_demo.graph.v_critical_incident_impact", "column_configs": sorted([
                        cc("province", match=True), cc("cause", match=True)], key=lambda c: c["column_name"])},
                    {"identifier": "ontology_demo.network.dim_cell", "column_configs": sorted([
                        cc("province", match=True), cc("technology", match=True), cc("site_type", match=True)], key=lambda c: c["column_name"])},
                    {"identifier": "ontology_demo.network.fact_network_incidents", "column_configs": sorted([
                        cc("cause", match=True), cc("incident_type", match=True),
                        cc("is_planned_maintenance", desc="TRUE = agreed maintenance window. Does not penalise availability and is not counted as a critical incident.")], key=lambda c: c["column_name"])},
                ]},
            "instructions": {
                "join_specs": [{"id": hid("C", "join"), "left": {"identifier": "ontology_demo.network.fact_network_incidents", "alias": "fact_network_incidents"},
                                "right": {"identifier": "ontology_demo.network.dim_cell", "alias": "dim_cell"},
                                "sql": ["`fact_network_incidents`.`cell_id` = `dim_cell`.`cell_id`", "--rt=FROM_RELATIONSHIP_TYPE_MANY_TO_ONE--"]}],
                "sql_snippets": {"filters": [{"id": hid("C", "filter", "critical"), "display_name": "Critical incident",
                                              "sql": ["NOT fact_network_incidents.is_planned_maintenance AND (fact_network_incidents.affected_customers >= 1000 OR fact_network_incidents.duration_min > 240)"],
                                              "synonyms": ["critical incidents", "major incidents", "outage crisis"]}]},
                # knowledge graph traversal as a tool: Incident -> Cell <- Line <- Customer
                "sql_functions": [{"id": hid("C", "fn", "impact"), "identifier": "ontology_demo.graph.incident_impact"}],
                "text_instructions": [{"id": hid("C", "txt"), "content": [
                    "## BUSINESS IMPACT OF AN INCIDENT (knowledge graph)\n"
                    "- To find WHICH CUSTOMERS an incident affects, use the function ontology_demo.graph.incident_impact(incident_id): it traverses Incident -> Cell <- Line <- Customer.\n"
                    "- If they ask about a segment (e.g. Enterprise), filter by segment in SQL and compute the totals (count, sum) in SQL; do not count them by hand in the text.\n"
                    "- The incident's 'affected_customers' is the network's estimate; the customers identified by the graph are the holders of lines served by the cell.\n"
                    "- Answer in English."]}],
                "example_question_sqls": sorted([{"id": hid("C", "ex", q), "question": [q], "sql": [sq], "usage_guidance": [g]} for q, sq, g in [
                    ("Which Enterprise customers were affected by incident INC-003662 and how much revenue do they represent?",
                     "SELECT customer_id, affected_lines, monthly_service_revenue_eur, count(*) OVER () AS total_enterprise_customers, sum(monthly_service_revenue_eur) OVER () AS total_enterprise_monthly_revenue_eur FROM ontology_demo.graph.incident_impact('INC-003662') WHERE segment = 'Enterprise' ORDER BY monthly_service_revenue_eur DESC",
                     "Pattern: impact of one incident on a segment, with totals computed in SQL."),
                    ("Which critical incidents in 2025 affected the most Enterprise customers?",
                     "SELECT incident_id, province, technology, start_time, enterprise_customers, enterprise_monthly_revenue_eur FROM ontology_demo.graph.v_critical_incident_impact WHERE year(start_time) = 2025 ORDER BY enterprise_customers DESC, enterprise_monthly_revenue_eur DESC LIMIT 10",
                     "Pattern: ranking of critical incidents by impact in the graph."),
                ]], key=lambda x: x["id"]),
            },
            "benchmarks": benchmarks(BENCH_NETWORK, "C"),
        },
    }


# ---------------------------------------------------------------- new format (Genie Agents API)
JOIN_RT = "--rt=FROM_RELATIONSHIP_TYPE_"


def _one(v):
    """Lists of strings in the v2 format become a single string."""
    return "\n".join(v) if isinstance(v, list) else v


def _cols(ccs):
    out = []
    for c in ccs:
        d = {"column": c["column_name"]}
        for k, v in c.items():
            if k != "column_name":
                d[k] = _one(v) if k == "description" else v
        out.append(d)
    return sorted(out, key=lambda x: x["column"])


def to_definition(ser: dict) -> dict:
    """serialized_space v2 -> definition for /api/2.0/genie/agents."""
    ds, ins = ser.get("data_sources", {}), ser.get("instructions", {})
    tables = []
    for t in ds.get("tables", []) + ds.get("metric_views", []):
        d = {"identifier": t["identifier"]}
        if t.get("description"):
            d["description"] = _one(t["description"])
        if t.get("column_configs"):
            d["column_configs"] = _cols(t["column_configs"])
        tables.append(d)
    resources = {"tables": sorted(tables, key=lambda x: x["identifier"])}
    if ins.get("sql_functions"):
        resources["sql_functions"] = sorted(ins["sql_functions"], key=lambda x: (x["id"], x["identifier"]))
    out_ins = {}
    if ins.get("text_instructions"):
        t = ins["text_instructions"][0]
        out_ins["text_instruction"] = {"id": t["id"], "content": _one(t["content"])}
    if ins.get("example_question_sqls"):
        out_ins["example_question_sqls"] = sorted([{k: _one(v) for k, v in e.items()} for e in ins["example_question_sqls"]], key=lambda x: x["id"])
    if ins.get("join_specs"):
        js = []
        for j in ins["join_specs"]:
            sql = [x for x in j["sql"] if not x.startswith(JOIN_RT)]
            rt = [x for x in j["sql"] if x.startswith(JOIN_RT)]
            d = {"id": j["id"], "left": j["left"], "right": j["right"], "sql": "\n".join(sql)}
            if rt:
                d["relationship_type"] = "GENIE_AGENT_JOIN_RELATIONSHIP_TYPE_" + rt[0][len(JOIN_RT):].rstrip("-")
            js.append(d)
        out_ins["join_specs"] = sorted(js, key=lambda x: x["id"])
    if ins.get("sql_snippets"):
        out_ins["sql_snippets"] = {k: sorted([{kk: (_one(vv) if kk == "sql" else vv) for kk, vv in x.items()} for x in v], key=lambda x: x["id"])
                                   for k, v in ins["sql_snippets"].items()}
    definition = {"config": {"sample_questions": [{"id": q["id"], "question": _one(q["question"])} for q in ser["config"]["sample_questions"]]},
                  "resources": resources}
    if out_ins:
        definition["instructions"] = out_ins
    if ser.get("benchmarks"):
        definition["benchmarks"] = {"questions": sorted([
            {"id": q["id"], "question": _one(q["question"]),
             "answer": [{"format": "GENIE_AGENT_BENCHMARK_ANSWER_FORMAT_" + a["format"], "content": _one(a["content"])} for a in q["answer"]]}
            for q in ser["benchmarks"]["questions"]], key=lambda x: x["id"], reverse=True)}
    return definition


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", required=True)
    ap.add_argument("--warehouse-id")
    ap.add_argument("--legacy-api", action="store_true", help="Use /api/2.0/genie/spaces with serialized_space")
    a = ap.parse_args()
    w = WorkspaceClient(profile=a.profile)
    wh = a.warehouse_id or [x for x in w.warehouses.list()][0].id
    w.workspace.mkdirs(PARENT)
    os.makedirs("genie", exist_ok=True)
    ids_path = "genie/space_ids.json"
    ids = json.load(open(ids_path)) if os.path.exists(ids_path) else {}
    specs = (("A", space_baseline()), ("A2", space_rules_as_text()), ("B", space_finance_customers()), ("C", space_network()))
    for key, spec in specs:
        assert len(spec["title"]) <= 63, f"display_name longer than 63 characters: {spec['title']}"
        existed = key in ids
        if a.legacy_api:
            ser = json.dumps(spec["serialized"], ensure_ascii=False)
            body = {"title": spec["title"], "description": spec["description"], "warehouse_id": wh, "serialized_space": ser}
            if key in ids:
                w.api_client.do("PATCH", f"/api/2.0/genie/spaces/{ids[key]}", body=body)
            else:
                body["parent_path"] = PARENT
                ids[key] = w.api_client.do("POST", "/api/2.0/genie/spaces", body=body)["space_id"]
        else:
            definition = to_definition(spec["serialized"])
            json.dump(definition, open(f"genie/agent_{key}.json", "w"), ensure_ascii=False, indent=1)
            body = {"display_name": spec["title"], "description": spec["description"], "warehouse_id": wh, "definition": definition}
            if key in ids:
                w.api_client.do("PATCH", f"/api/2.0/genie/agents/{ids[key]}",
                                query={"update_mask": "display_name,description,warehouse_id,definition"}, body=body)
            else:
                body["parent_path"] = PARENT
                ids[key] = w.api_client.do("POST", "/api/2.0/genie/agents", body=body)["name"].split("/", 1)[1]
        print(f"{'updated' if existed else 'created'} {key}: {spec['title']} ({ids[key]})")
        json.dump(ids, open(ids_path, "w"), indent=1)
    host = w.config.host.rstrip("/")
    for k, v in ids.items():
        print(f"  {k}: {host}/genie/rooms/{v}")


if __name__ == "__main__":
    main()
