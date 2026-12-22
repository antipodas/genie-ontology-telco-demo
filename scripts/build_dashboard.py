#!/usr/bin/env python3
"""Builds dashboard/dashboard.json (AI/BI) from the metric views.

The queries use schema.table (the catalog is set by --dataset-catalog ontology_demo).
"""
import json
import os

DATASETS = {
    "ds_kpis_year": """SELECT
  (SELECT MEASURE(`ARPU`) FROM finance.mv_revenue WHERE `Year` = 2025) AS arpu,
  (SELECT MEASURE(`Service revenue`) FROM finance.mv_revenue WHERE `Year` = 2025) AS service_revenue,
  (SELECT MEASURE(`Churn rate`) FROM customers.mv_churn WHERE `Year` = 2025) AS churn,
  (SELECT MEASURE(`NPS`) FROM customers.mv_nps WHERE `Year` = 2025) AS nps,
  (SELECT MEASURE(`Network availability`) FROM network.mv_network_availability WHERE `Year` = 2025) AS availability""",
    "ds_revenue_month": """SELECT `Month` AS month, `Year` AS fiscal_year,
  MEASURE(`ARPU`) AS arpu,
  MEASURE(`Service revenue`) AS service_revenue,
  MEASURE(`Device sales`) AS device_sales
FROM finance.mv_revenue GROUP BY ALL ORDER BY month""",
    "ds_churn_month": """SELECT `Month` AS month, `Year` AS fiscal_year,
  MEASURE(`Churn rate`) AS churn,
  MEASURE(`Voluntary disconnections`) AS voluntary_disconnections,
  MEASURE(`Non-payment disconnections`) AS non_payment_disconnections
FROM customers.mv_churn GROUP BY ALL ORDER BY month""",
    "ds_nps_channel": """SELECT `Survey channel` AS channel, `Year` AS fiscal_year, MEASURE(`NPS`) AS nps, MEASURE(`Surveys`) AS surveys
FROM customers.mv_nps WHERE `Year` = 2025 GROUP BY ALL ORDER BY nps DESC""",
    "ds_audiovisual_levy": """SELECT `Year` AS fiscal_year,
  MEASURE(`Service revenue`) AS service_revenue,
  CASE `Year` WHEN 2024 THEN 0.009 WHEN 2025 THEN 0.012 ELSE 0.015 END AS audiovisual_planning_rate,
  MEASURE(`Service revenue`) * CASE `Year` WHEN 2024 THEN 0.009 WHEN 2025 THEN 0.012 ELSE 0.015 END AS audiovisual_contribution
FROM finance.mv_revenue GROUP BY ALL ORDER BY fiscal_year""",
    "ds_network_month": """SELECT `Month` AS month, `Year` AS fiscal_year, MEASURE(`Network availability`) AS availability,
  MEASURE(`Unplanned outage minutes`) AS outage_minutes
FROM network.mv_network_availability GROUP BY ALL ORDER BY month""",
}

EUR = {"type": "number-currency", "currencyCode": "EUR", "decimalPlaces": {"type": "exact", "places": 2}}
EUR_M = {"type": "number-currency", "currencyCode": "EUR", "abbreviation": "compact", "decimalPlaces": {"type": "max", "places": 2}}
PCT2 = {"type": "number-percent", "decimalPlaces": {"type": "exact", "places": 2}}
PCT4 = {"type": "number-percent", "decimalPlaces": {"type": "exact", "places": 3}}
NUM1 = {"type": "number", "decimalPlaces": {"type": "exact", "places": 1}}


def text(name, lines, x, y, w, h):
    return {"widget": {"name": name, "multilineTextboxSpec": {"lines": lines}}, "position": {"x": x, "y": y, "width": w, "height": h}}


def counter(name, title, field, fmt, x, y):
    return {"widget": {"name": name,
                       "queries": [{"name": "main_query", "query": {"datasetName": "ds_kpis_year",
                                    "fields": [{"name": field, "expression": f"`{field}`"}], "disaggregated": True}}],
                       "spec": {"version": 2, "widgetType": "counter",
                                "encodings": {"value": {"fieldName": field, "displayName": title, "format": fmt}},
                                "frame": {"showTitle": True, "title": title}}},
            "position": {"x": x, "y": y, "width": 3, "height": 3}}


def chart(name, kind, title, ds, xfield, yfields, x, y, w=6, h=5, xtype="temporal", desc=None):
    fields = [{"name": xfield, "expression": f"`{xfield}`"}] + [{"name": f, "expression": f"`{f}`"} for f, _, _ in yfields]
    if len(yfields) == 1:
        f, dn, fmt = yfields[0]
        yenc = {"fieldName": f, "displayName": dn, "scale": {"type": "quantitative"}, "format": fmt}
    else:
        yenc = {"scale": {"type": "quantitative"}, "fields": [{"fieldName": f, "displayName": dn} for f, dn, _ in yfields]}
    frame = {"showTitle": True, "title": title}
    if desc:
        frame.update({"showDescription": True, "description": desc})
    return {"widget": {"name": name,
                       "queries": [{"name": "main_query", "query": {"datasetName": ds, "fields": fields, "disaggregated": True}}],
                       "spec": {"version": 3, "widgetType": kind,
                                "encodings": {"x": {"fieldName": xfield, "displayName": xfield, "scale": {"type": xtype}}, "y": yenc},
                                "frame": frame}},
            "position": {"x": x, "y": y, "width": w, "height": h}}


def table(name, title, ds, cols, x, y, w=6, h=5):
    return {"widget": {"name": name,
                       "queries": [{"name": "main_query", "query": {"datasetName": ds,
                                    "fields": [{"name": c, "expression": f"`{c}`"} for c, _, _ in cols], "disaggregated": True}}],
                       "spec": {"version": 2, "widgetType": "table",
                                "encodings": {"columns": [dict({"fieldName": c, "displayName": dn}, **({"format": f} if f else {})) for c, dn, f in cols]},
                                "frame": {"showTitle": True, "title": title}}},
            "position": {"x": x, "y": y, "width": w, "height": h}}


layout = [
    text("title", ["# Unity Ontology Demo · Executive Dashboard\n"], 0, 0, 12, 1),
    text("subtitle", ["Official KPIs calculated on Unity Catalog's certified metric views. ",
                      "Fiscal year = calendar year. Excludes internal accounts (TST-) and, for ARPU and churn, M2M/IoT lines."], 0, 1, 12, 1),
    counter("kpi-arpu", "ARPU 2025 (€/line/month)", "arpu", EUR, 0, 2),
    counter("kpi-churn", "Voluntary churn per month 2025", "churn", PCT2, 3, 2),
    counter("kpi-nps", "NPS 2025", "nps", NUM1, 6, 2),
    counter("kpi-avail", "Network availability 2025", "availability", PCT4, 9, 2),
    chart("arpu-month", "line", "Official monthly ARPU", "ds_revenue_month", "month", [("arpu", "ARPU (€)", EUR)], 0, 5,
          desc="Service revenue (excluding devices, activations and penalties) / billed lines. Excludes M2M/IoT and internal accounts."),
    chart("revenue-month", "bar", "Service revenue vs device sales", "ds_revenue_month", "month",
          [("service_revenue", "Service revenue", EUR_M), ("device_sales", "Device sales", EUR_M)], 6, 5,
          desc="Device sales are NOT service revenue and are not part of the ARPU."),
    chart("churn-month", "line", "Monthly voluntary churn", "ds_churn_month", "month", [("churn", "Churn", PCT2)], 0, 10,
          desc="Voluntary disconnections (port-out + voluntary cancellation) / base at the start of the month. Non-payment is NOT churn."),
    chart("nps-channel", "bar", "NPS by survey channel (2025)", "ds_nps_channel", "channel", [("nps", "NPS", NUM1)], 6, 10, xtype="categorical",
          desc="NPS = % promoters (9-10) − % detractors (0-6). It is not the average score."),
    table("audiovisual-levy", "Audiovisual Fund contribution by fiscal year (Finance planning rates)", "ds_audiovisual_levy",
          [("fiscal_year", "Fiscal year", None), ("service_revenue", "Base: service revenue", EUR),
           ("audiovisual_planning_rate", "Planning rate", PCT2), ("audiovisual_contribution", "Contribution (€)", EUR)], 0, 15),
    chart("network-month", "line", "Monthly network availability", "ds_network_month", "month", [("availability", "Availability", PCT4)], 6, 15,
          desc="1 − unplanned FULL_OUTAGE minutes / cell-minutes. Planned maintenance does not penalise."),
    text("glossary", ["## KPI glossary (sources: Finance, Commercial and Network Operations)\n", "\n",
                      "- **Fiscal year**: calendar year (January-December). Reporting quarters: 1Q25, 2Q25...\n",
                      "- **Audiovisual Fund planning rates**: 2024 = 0.90 %, 2025 = 1.20 %, 2026 = 1.50 %. The table ref_regulatory_levies only stores the current rate (1.50 %).\n",
                      "- **Official churn**: voluntary disconnections only. NON_PAYMENT, PREPAID_TO_POSTPAID and OWNER_CHANGE are not churn.\n",
                      "- **Billing source**: finance.fact_monthly_billing (excluding VAT). The legacy table legacy.sap_bw_billing is deprecated.\n"], 0, 20, 12, 3),
]

dashboard = {
    "datasets": [{"name": k, "displayName": k.replace("ds_", "").replace("_", " ").title(),
                  "queryLines": [l + "\n" for l in v.splitlines()]} for k, v in DATASETS.items()],
    "pages": [{"name": "executive", "displayName": "Executive", "pageType": "PAGE_TYPE_CANVAS", "layoutVersion": "GRID_V1", "layout": layout}],
    "uiSettings": {"theme": {
        "canvasBackgroundColor": {"light": "#F7F9FC", "dark": "#1F272D"},
        "widgetBackgroundColor": {"light": "#FFFFFF", "dark": "#11171C"},
        "fontColor": {"light": "#0B2545", "dark": "#E8ECF0"},
        "selectionColor": {"light": "#2272B4", "dark": "#8ACAFF"},
        "visualizationColors": ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00", "#F0E442"],
        "widgetHeaderAlignment": "LEFT"}},
}

if __name__ == "__main__":
    os.makedirs("dashboard", exist_ok=True)
    json.dump(dashboard, open("dashboard/dashboard.json", "w"), ensure_ascii=False, indent=1)
    # also dumps the queries with the catalog prefix so they can be tested
    with open("/tmp/dash_queries.sql", "w") as f:
        for k, v in DATASETS.items():
            q = v.replace("finance.", "ontology_demo.finance.").replace("customers.", "ontology_demo.customers.").replace("network.", "ontology_demo.network.")
            f.write(q + ";\n")
    print("ok")
