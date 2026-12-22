#!/usr/bin/env python3
"""Creates saved SQL queries (the source of the 'learned knowledge') and runs them
so that they appear in the query history.

Usage: python3 scripts/create_queries.py --profile <profile>
"""
import argparse
import json

from databricks.sdk import WorkspaceClient

PARENT = "/Workspace/Shared/Unity Ontology Demo/Queries"

QUERIES = [
    ("Unity Ontology Demo · Official ARPU by year (Finance)",
     "Finance official ARPU: service revenue / billed lines, excluding M2M/IoT and TST- internal accounts.",
     """-- OFFICIAL ARPU (Finance Office)
-- Service revenue = SERVICE_FEE + ADDITIONAL_USAGE + ROAMING (no devices, activations or penalties)
-- Excludes M2M/IoT lines and internal accounts (segment Internal / TST-)
SELECT `Year`, MEASURE(`ARPU`) AS arpu_eur
FROM ontology_demo.finance.mv_revenue
GROUP BY ALL
ORDER BY 1"""),
    ("Unity Ontology Demo · Monthly voluntary churn (Commercial)",
     "Official churn = voluntary disconnections (port-out + voluntary cancellation) / base at the start of the month. Non-payment is not churn.",
     """-- OFFICIAL CHURN (Commercial Directorate): only PORT_OUT and VOLUNTARY_CANCELLATION
-- NON_PAYMENT = involuntary churn (shown separately). PREPAID_TO_POSTPAID and OWNER_CHANGE are not churn.
SELECT `Month`, MEASURE(`Churn rate`) AS churn, MEASURE(`Voluntary disconnections`) AS voluntary_disconnections, MEASURE(`Non-payment disconnections`) AS non_payment_disconnections
FROM ontology_demo.customers.mv_churn
GROUP BY ALL
ORDER BY 1"""),
    ("Unity Ontology Demo · Audiovisual Fund contribution by fiscal year (Levy planning)",
     "Finance planning rates: 2024 0.90%, 2025 1.20%, 2026 1.50%. The levy table only stores the current rate.",
     """-- PLANNING rates for the Audiovisual Fund contribution (Finance)
-- 2024 = 0.90 % | 2025 = 1.20 % | 2026 = 1.50 %
-- NOTE: ref_regulatory_levies.current_rate_pct and fact_monthly_billing.audiovisual_levy_pct only store the current value (1.50 %)
SELECT `Year`,
       MEASURE(`Service revenue`) AS service_revenue_base,
       CASE `Year` WHEN 2024 THEN 0.90 WHEN 2025 THEN 1.20 ELSE 1.50 END AS planning_rate_pct,
       MEASURE(`Service revenue`) * CASE `Year` WHEN 2024 THEN 0.0090 WHEN 2025 THEN 0.0120 ELSE 0.0150 END AS contribution_eur
FROM ontology_demo.finance.mv_revenue
GROUP BY ALL
ORDER BY 1"""),
    ("Unity Ontology Demo · NPS by channel (Customer Experience)",
     "NPS = % promoters (9-10) - % detractors (0-6). It is not the average score.",
     """SELECT `Year`, `Survey channel`, MEASURE(`NPS`) AS nps, MEASURE(`Surveys`) AS surveys
FROM ontology_demo.customers.mv_nps
GROUP BY ALL
ORDER BY 1, 3 DESC"""),
    ("Unity Ontology Demo · Monthly network availability (NOC)",
     "Availability = 1 - unplanned FULL_OUTAGE minutes / cell-minutes. Planned maintenance does not penalise.",
     """SELECT `Month`, MEASURE(`Network availability`) AS availability, MEASURE(`Unplanned outage minutes`) AS unplanned_outage_minutes
FROM ontology_demo.network.mv_network_availability
GROUP BY ALL
ORDER BY 1"""),
    ("Unity Ontology Demo · Critical incidents by province (NOC)",
     "Critical incident = unplanned and (affected_customers >= 1000 or duration > 240 min).",
     """-- CRITICAL incident = NOT planned maintenance AND (affected_customers >= 1000 OR duration_min > 240)
SELECT c.province, year(i.start_time) AS year,
       count_if(NOT i.is_planned_maintenance AND (i.affected_customers >= 1000 OR i.duration_min > 240)) AS critical_incidents
FROM ontology_demo.network.fact_network_incidents i
JOIN ontology_demo.network.dim_cell c USING (cell_id)
GROUP BY ALL
ORDER BY year, critical_incidents DESC"""),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", required=True)
    ap.add_argument("--warehouse-id", default=None)
    a = ap.parse_args()
    w = WorkspaceClient(profile=a.profile)
    wh = a.warehouse_id or [x for x in w.warehouses.list()][0].id
    w.workspace.mkdirs(PARENT)
    existing = {q.display_name: q.id for q in w.queries.list()}
    for name, desc, sql in QUERIES:
        body = {"query": {"display_name": name, "description": desc, "query_text": sql,
                          "warehouse_id": wh, "parent_path": PARENT}}
        if name in existing:
            w.api_client.do("PATCH", f"/api/2.0/sql/queries/{existing[name]}",
                            body={"update_mask": "query_text,description,warehouse_id", "query": body["query"]})
            print("updated:", name)
        else:
            r = w.api_client.do("POST", "/api/2.0/sql/queries", body=body)
            print("created:", name, r.get("id"))
        # run it (leaves a trace in the query history)
        w.statement_execution.execute_statement(statement=sql, warehouse_id=wh, wait_timeout="50s")


if __name__ == "__main__":
    main()
