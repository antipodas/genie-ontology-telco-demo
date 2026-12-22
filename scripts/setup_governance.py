#!/usr/bin/env python3
"""
MODELLED KNOWLEDGE · Semantic governance of Viewo Telecom (idempotent)

  1. Governed tags + Domains / Subdomains   (Discover → Domains)
  2. Assign catalog and schemas to domains  (SET TAG ...)
  3. Certify / deprecate assets             (system.certification_status)
  4. Pages: business definitions            (Discover → Pages)

Usage:
  python3 scripts/setup_governance.py --profile <profile> [--page-levies]

  --page-levies  also creates the "planning rates" Page for regulatory levies (off by default,
                 so that in the demo this knowledge comes ONLY from the notebook = learned).
"""
import argparse
import sys

from databricks.sdk import WorkspaceClient

ROOT = "Unity Ontology Demo"
SUBDOMAINS = {
    "Finance": ("Billing, revenue, ARPU, reporting calendar and regulatory levies",
                "Finance domain of Viewo Telecom (Finance Office). Assets: finance.fact_monthly_billing, "
                "finance.mv_revenue (certified ARPU and service revenue), finance.dim_calendar (fiscal year = calendar year, quarters Q1-Q4), "
                "finance.ref_regulatory_levies. The legacy schema (SAP BW) is deprecated."),
    "Customers": ("Customer base, disconnections, churn and NPS",
                  "Customers domain of Viewo Telecom (Commercial Directorate). Assets: customers.fact_monthly_base, "
                  "customers.mv_churn (certified voluntary churn), customers.mv_nps (certified NPS), dim_customer, dim_line, dim_plan."),
    "Network": ("Network availability and incidents",
                "Network domain of Viewo Telecom (Network Operations / NOC). Assets: network.mv_network_availability (certified), "
                "network.fact_network_incidents, network.dim_cell, network.agg_daily_availability."),
}
SCHEMA_DOMAIN = {"finance": "Finance", "legacy": "Finance", "customers": "Customers", "network": "Network", "graph": "Network", "reference": None}

CERTIFIED = [
    "ontology_demo.finance.mv_revenue", "ontology_demo.finance.fact_monthly_billing", "ontology_demo.finance.dim_calendar",
    "ontology_demo.customers.mv_churn", "ontology_demo.customers.mv_nps", "ontology_demo.customers.fact_monthly_base",
    "ontology_demo.customers.dim_customer", "ontology_demo.customers.dim_line",
    "ontology_demo.network.mv_network_availability", "ontology_demo.network.agg_daily_availability",
]
DEPRECATED = ["ontology_demo.legacy.sap_bw_billing"]

PAGES = [
    ("Finance", "ARPU (Unity Ontology Demo)", ["ARPU", "average revenue per line", "average revenue per user", "ARPL"],
     "Viewo Telecom's official ARPU: service revenue / billed lines per month, excluding M2M/IoT and internal accounts.",
     """### Definition
**ARPU = service revenue / lines billed in the month** (euros per line and month, excluding VAT).

- **Service revenue** = SERVICE_FEE + ADDITIONAL_USAGE + ROAMING. It does **not** include DEVICE_SALE, ACTIVATION_FEE or EARLY_TERMINATION_FEE.
- **M2M/IoT** lines and **internal accounts** (segment Internal, customer_id TST-) are excluded.
- For a year or quarter: weighted average (service revenue of the period / line-months of the period).

### Certified source
`ontology_demo.finance.mv_revenue` → ``MEASURE(`ARPU`)``

### Reference values
2024 = €28.62 · 2025 = €29.59

**Owner:** Finance Office · Management Control"""),
    ("Finance", "Reporting calendar (Unity Ontology Demo)", ["fiscal year", "FY", "calendar year", "1Q25", "quarter", "9M"],
     "Viewo Telecom's fiscal year is the calendar year; quarters are reported as 1Q25, 2Q25, 3Q25, 4Q25.",
     """### Definition
Viewo Telecom's **fiscal year** matches the **calendar year** (1 January → 31 December).

| Label | Period |
|---|---|
| 1Q25 | January-March 2025 |
| 2Q25 | April-June 2025 |
| 3Q25 | July-September 2025 |
| 4Q25 | October-December 2025 |
| 9M25 / January-September | cumulative 1Q25 + 2Q25 + 3Q25 |

### Certified source
`ontology_demo.finance.dim_calendar` (columns `year`, `quarter`, `reporting_quarter`). In the metric views: dimensions `Year`, `Quarter` and `Reporting quarter`."""),
    ("Finance", "Official billing source (Unity Ontology Demo)", ["billing", "revenue", "SAP BW"],
     "Official billing is finance.fact_monthly_billing (excluding VAT). legacy.sap_bw_billing is deprecated.",
     """### Which table to use
- ✅ **Official:** `ontology_demo.finance.fact_monthly_billing` (amounts **excluding VAT**) and the metric view `ontology_demo.finance.mv_revenue`.
- ❌ **Deprecated:** `ontology_demo.legacy.sap_bw_billing` → amounts **including VAT (21 %)** and March 2025 loaded **twice**. Do not use for reporting."""),
    ("Customers", "Churn (Unity Ontology Demo)", ["churn", "attrition", "customer loss", "churn rate", "monthly churn"],
     "Viewo Telecom's official churn = voluntary disconnections / base at the start of the month. Non-payment, migrations and owner changes are NOT churn.",
     """### Definition
**Monthly churn rate = voluntary disconnections in the month / base at the start of the month.**

| disconnection_reason | Is it churn? |
|---|---|
| PORT_OUT | ✅ Yes |
| VOLUNTARY_CANCELLATION | ✅ Yes |
| NON_PAYMENT | ❌ No (involuntary churn, reported separately) |
| PREPAID_TO_POSTPAID | ❌ No (the customer stays) |
| OWNER_CHANGE | ❌ No |

- Scope: excludes **M2M/IoT** lines and **internal accounts**.
- Multi-month period: voluntary disconnections / sum of the base at the start of each month.

### Certified source
`ontology_demo.customers.mv_churn` → ``MEASURE(`Churn rate`)``

Reference values: 2024 = 0.59 % · 2025 = 0.65 % per month.

**Owner:** Commercial Directorate · Customer Intelligence"""),
    ("Customers", "NPS (Unity Ontology Demo)", ["NPS", "net promoter score", "recommendation"],
     "Viewo Telecom's NPS = % promoters (9-10) minus % detractors (0-6). It is not the average score.",
     """### Definition
**NPS = % promoters (9-10) − % detractors (0-6)**, on a scale from −100 to +100. It is **not** the average score.

Surveys from internal accounts (TST-) are excluded.

### Certified source
`ontology_demo.customers.mv_nps` → ``MEASURE(`NPS`)``"""),
    ("Customers", "Internal and test accounts (Unity Ontology Demo)", ["TST", "test accounts", "internal lines", "Internal segment"],
     "Customers with segment Internal (customer_id starts with TST-) are employees, lab and test lines: they are excluded from all KPIs.",
     """Customers with `segment = 'Internal'` (their `customer_id` starts with **TST-**) are employee, lab and network test lines.
**They are excluded from ALL KPIs** (revenue, ARPU, customer base, churn, NPS). The certified metric views already apply this filter."""),
    ("Network", "Network availability (Unity Ontology Demo)", ["availability", "uptime", "network SLA", "service availability"],
     "Availability = 1 − unplanned FULL_OUTAGE minutes / cell-minutes. Planned maintenance does not penalise.",
     """### Definition
**Availability = 1 − (unplanned FULL_OUTAGE minutes) / (available cell-minutes).**
- Planned maintenance and degradations do **not** penalise.
- SLA target ≥ 99.98 %.

### Certified source
`ontology_demo.network.mv_network_availability` → ``MEASURE(`Network availability`)``"""),
    ("Network", "Critical incident (Unity Ontology Demo)", ["critical incident", "major incident", "network crisis"],
     "Critical incident = unplanned and (≥ 1,000 affected customers or longer than 4 hours).",
     """An incident in `ontology_demo.network.fact_network_incidents` is **critical** if it is **NOT planned maintenance** and also:
- `affected_customers >= 1000`, **or**
- `duration_min > 240` (more than 4 hours).

They are escalated to the Crisis Committee and reported to the CNMC."""),
]

PAGE_LEVIES = ("Finance", "Regulatory levy planning rates (Unity Ontology Demo)",
               ["planning rates", "planned rates", "Audiovisual Fund", "audiovisual levy", "CNMC", "CNMC general operator levy", "operator levy"],
               "Planning rates by fiscal year: Audiovisual Fund 0.90 % (2024), 1.20 % (2025), 1.50 % (2026); CNMC general operator levy 0.08 % (2024), 0.10 % (2025), 0.10 % (2026).",
               """| Levy | 2024 | 2025 | 2026 |
|---|---|---|---|
| Audiovisual Fund contribution | 0.90 % | 1.20 % | 1.50 % |
| CNMC general operator levy | 0.08 % | 0.10 % | 0.10 % |

Base: service revenue (excluding devices, excluding VAT). `ref_regulatory_levies` only stores the rate in force.""")


def sql(w, wh, stmt):
    r = w.statement_execution.execute_statement(statement=stmt, warehouse_id=wh, wait_timeout="50s")
    ok = r.status.state.value == "SUCCEEDED"
    print(("  ✓ " if ok else "  ✗ ") + stmt[:110] + ("" if ok else f"  -> {r.status.error.message[:200]}"))
    return ok


ICONS = {ROOT: ("STRATEGY", "#0066FF"), "Finance": ("COINS", "#00A389"), "Customers": ("USERS_THREE", "#8A63D2"), "Network": ("PLUGS_CONNECTED", "#E5862E")}
DOMAIN_LIMIT = 300   # per-account limit observed; the whole account shares the quota


def ensure_domain(w, tag_key, subtitle, description, parent_id=None, owner_ids=None):
    """Creates or updates a published domain, with icon and owners, ready for Ontology Manager."""
    existing = {d["tag_key"]: d for d in list_domains(w)}
    icon_name, color = ICONS.get(tag_key.split("/")[-1], ICONS[ROOT])
    body = {"tag_key": tag_key, "display_name": tag_key.split("/")[-1] if parent_id else tag_key,
            "subtitle": subtitle, "description": description, "icon": {"name": icon_name, "color": color}}
    if owner_ids:
        body["business_owner_ids"] = owner_ids
        body["technical_owner_ids"] = owner_ids
    if parent_id:
        body["parent_domain_id"] = parent_id
    if tag_key in existing:
        d = existing[tag_key]
        mask = "display_name,subtitle,description,icon" + (",business_owner_ids,technical_owner_ids" if owner_ids else "")
        d = w.api_client.do("PATCH", f"/api/2.0/domains/{d['domain_id']}", query={"update_mask": mask}, body=body)
        print(f"  = domain updated: {tag_key}")
    else:
        try:
            w.api_client.do("POST", "/api/2.1/tag-policies", body={"tag_key": tag_key, "description": description[:500]})
        except Exception as e:  # already exists
            if "ALREADY_EXISTS" not in str(e) and "already exists" not in str(e).lower():
                print("  tag policy warning:", e)
        d = w.api_client.do("POST", "/api/2.0/domains", body=body)
        print(f"  + domain created: {tag_key} ({d['domain_id']})")
    if d.get("effective_draft"):
        publish_domain(w, d)
    return d["domain_id"]


def publish_domain(w, d):
    """New domains can stay in draft (visible only to their owners) until they are published."""
    error = ""
    for field in ("draft", "effective_draft"):
        try:
            r = w.api_client.do("PATCH", f"/api/2.0/domains/{d['domain_id']}", query={"update_mask": field}, body={field: False})
            if not r.get("effective_draft"):
                print(f"    published: {d['tag_key']}")
                return
        except Exception as e:
            error = str(e)[:120]
    print(f"    warning: {d['tag_key']} is still a draft; publish it in Discover → Ontology. {error}")


def domain_capacity(w, needed):
    """Prevents the SDK from retrying forever if the account has already reached the domain limit."""
    doms = list_domains(w)
    mine = [d for d in doms if d["tag_key"] == ROOT or d["tag_key"].startswith(ROOT + "/")]
    free = DOMAIN_LIMIT - len(doms)
    missing = needed - len(mine)
    print(f"  domains in the account: {len(doms)} of {DOMAIN_LIMIT} · from this demo: {len(mine)} · still to create: {max(missing, 0)}")
    return missing <= free


def list_domains(w):
    out, token = [], None
    while True:
        r = w.api_client.do("GET", "/api/2.0/domains", query={"page_token": token} if token else None)
        out += r.get("domains", [])
        token = r.get("next_page_token")
        if not token:
            return out


def ensure_page(w, domain_id, title, synonyms, description, body):
    pages, token = [], None
    while True:
        r = w.api_client.do("GET", "/api/2.0/knowledge/pages", query={"page_token": token} if token else None)
        pages += r.get("pages", [])
        token = r.get("next_page_token")
        if not token:
            break
    payload = {"display_name": title, "domain": f"domains/{domain_id}", "description": description,
               "synonyms": synonyms, "body": body, "state": "PUBLISHED"}
    for p in pages:
        if p.get("display_name") == title:
            pid = p["name"].split("/")[1]
            w.api_client.do("PATCH", f"/api/2.0/knowledge/pages/{pid}",
                            query={"update_mask": "description,synonyms,body,state"}, body=payload)
            print(f"  = page updated: {title}")
            return
    r = w.api_client.do("POST", "/api/2.0/knowledge/pages", body=payload)
    print(f"  + page created: {title} ({r.get('name')})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", required=True)
    ap.add_argument("--warehouse-id")
    ap.add_argument("--page-levies", action="store_true")
    ap.add_argument("--skip-domains", action="store_true",
                    help="Skips domains and Pages (account-level objects). The script also skips them on its own if the account has no room.")
    a = ap.parse_args()
    w = WorkspaceClient(profile=a.profile)
    wh = a.warehouse_id or [x for x in w.warehouses.list()][0].id

    if a.skip_domains:
        print("1, 2, 4) Domains and Pages skipped (--skip-domains)")
    elif not domain_capacity(w, 1 + len(SUBDOMAINS)):
        print("1, 2, 4) The account has no room for the demo domains (limit of 300 per account).\n"
              "         Domains and Pages are skipped: Ontology Manager will show the assets but not the domains.\n"
              "         Delete domains you do not use and run this script again.")
    else:
        governance_domains(w, wh, a.page_levies)
    print("3) Certify / deprecate")
    for t in CERTIFIED:
        sql(w, wh, f"SET TAG ON TABLE {t} `system.certification_status` = `certified`")
    for t in DEPRECATED:
        sql(w, wh, f"SET TAG ON TABLE {t} `system.certification_status` = `deprecated`")
        sql(w, wh, f"COMMENT ON TABLE {t} IS 'DEPRECATED. Legacy SAP BW extract: amounts INCLUDE VAT and March 2025 is duplicated. Use ontology_demo.finance.fact_monthly_billing instead.'")
    print("Done.")


def governance_domains(w, wh, page_levies):
    print("1) Domains")
    owners = [int(w.current_user.me().id)]
    root_id = ensure_domain(w, ROOT, "Unity Ontology Demo · synthetic data",
                            "Viewo Telecom root domain. Subdomains: Finance, Customers and Network.", owner_ids=owners)
    sub_ids = {}
    for name, (subtitle, desc) in SUBDOMAINS.items():
        sub_ids[name] = ensure_domain(w, f"{ROOT}/{name}", subtitle, desc, parent_id=root_id, owner_ids=owners)

    print("2) Assign assets to domains (tags on catalog and schemas; tables inherit them)")
    sql(w, wh, f"SET TAG ON CATALOG ontology_demo `{ROOT}`")
    for schema, dom in SCHEMA_DOMAIN.items():
        if dom:
            sql(w, wh, f"SET TAG ON SCHEMA ontology_demo.{schema} `{ROOT}/{dom}`")

    print("4) Pages (business definitions)")
    pages = PAGES + ([PAGE_LEVIES] if page_levies else [])
    for dom, title, syn, desc, body in pages:
        ensure_page(w, sub_ids[dom], title, syn, desc, body)


if __name__ == "__main__":
    sys.exit(main())
