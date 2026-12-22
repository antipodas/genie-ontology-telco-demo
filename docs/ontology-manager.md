# Demo walkthrough: Unity Ontology in Ontology Manager

About 15 minutes. Run `bash deploy.sh <profile>` first; it prints every link used below.

Ontology Manager is the control plane of Unity Ontology: in the workspace (or in Genie One) open **Discover** and click the **Ontology** tab (`/discover/ontology`). It is generally available since 16 December 2026.

## 1. The problem (2 minutes)

Open agent **A · Baseline** and ask: *What was Viewo Telecom's ARPU in 2024?*

It writes valid SQL over the billing table and divides all revenue by all lines, device sales and IoT lines included. The number looks plausible and is wrong. On the benchmark it gets **0 of 15** questions right.

Then open **A2 · Rules as text**, which has the same tables plus every business rule written as instructions. It does much better, but not all the way: prose leaves room for interpretation (which lines count, how to weight months, which quarter is "1Q25").

## 2. The domain view (3 minutes)

In Ontology Manager, search **Unity Ontology Demo** and open it. The domain shows:

- Three subdomains: **Finance**, **Customers** and **Network**, each with an owner.
- Counters for pages, ontology snippets, metric views, Genie agents and certified assets.
- The certified metric views (`mv_revenue`, `mv_churn`, `mv_nps`, `mv_network_availability`) and the deprecated legacy extract.

Open **Finance**: its pages (ARPU, Reporting calendar, Official billing source), the certified metric view and agent **B**. Open the **ARPU** page: the definition, its synonyms ("average revenue per user", "ARPL"…) and the certified source, ``MEASURE(`ARPU`)`` on `ontology_demo.finance.mv_revenue`.

Point out where each piece of context lives (all of it in Unity Catalog):

| Piece | Where |
|---|---|
| What a column is | Column comments |
| How tables join | Primary and foreign keys (`sql/03b_keys.sql`) |
| How a KPI is calculated | Certified metric view |
| What a business term means | Page in the domain |
| Which source to trust | `system.certification_status` |

## 3. The naming trap (2 minutes)

In Catalog, open `ontology_demo.legacy.sap_bw_billing`: it calls the same things `cust_ref`, `line_ref`, `gross_amount` and `period` (text, yyyyMM), includes VAT and duplicates a month. It is tagged **deprecated**, its column comments say what each column is equivalent to, and the page **Official billing source** points to `finance.fact_monthly_billing`. Ask Genie One *How much did Viewo Telecom bill in 2024?*: it answers €21.16 M net of VAT from the certified `Total revenue` measure.

## 4. Learned knowledge and the conflict (3 minutes)

Nobody modeled the 2024 planning rate of the CNMC general operator levy: it only exists in the Finance notebook. Unity Ontology learns rules like this one from notebooks, saved queries and dashboards as **ontology snippets** (Admin → Databricks sources shows the last ingestion). Ingestion runs in the background and can take until the next day for brand-new assets, so deploy the day before the demo.

Ask Genie One: *What planning rate did Viewo Telecom's Finance team use for the CNMC general operator levy in 2024?* Once the snippet exists, the answer (0.08 %) cites it. Right after a fresh deploy Genie One says it cannot find the rate: that is the gap step 5 closes.

The deprecated Marketing draft notebook still uses an older churn definition (all disconnections). Ask *What was Viewo Telecom's average monthly churn rate in 2025?*: Genie One reads the certified `mv_churn` metric view and the Churn page and answers 0.65 % (voluntary disconnections only), because modeled knowledge and certified assets rank above learned knowledge.

## 5. From learned to modeled: Import knowledge (2 minutes)

Click **Import** in Ontology Manager and import [docs/import/levy_planning_rates.md](import/levy_planning_rates.md) into the **Finance** domain. Review the draft page and publish it. The planning rates are now modeled knowledge, with an owner, instead of a rule hidden in a notebook. Ask the CNMC question again a few minutes later. (Without the UI: `python3 scripts/setup_governance.py --profile <profile> --page-levies` publishes the same page.)

Avoid **Ask Genie Code** for destructive changes during a live demo: it applies changes without confirmation and they cannot be undone.

## 6. Health and the review queue (2 minutes)

Run `scripts/demo_questions.sh <profile>` before the session (or ask the questions above live). After a few minutes:

- The **Detail** tab shows how many Genie One conversations retrieved and cited the domain, and its most referenced pages and snippets. A domain that is often retrieved but rarely cited needs better pages or metric views.
- The **Review queue** lists Genie's suggestions (domains to create, assets to add to a domain), each with its rationale. Accept one live.

## 7. The same context from any agent (1 minute)

```bash
python3 scripts/ontology_mcp_demo.py --profile <profile>
```

An external agent connects to the Genie One MCP server and calls `ontology_list_domains` and `ontology_search`: it gets the same pages and snippets that Genie One uses, with the caller's own permissions. Then `genie_ask` answers the churn question end to end.

## 8. The proof

`scripts/show_benchmarks.sh <profile>` prints the benchmark scores of the four agents on the same questions. See the Results section of the README.

## Notes for a shared account

Unity Ontology is account-wide. In a shared demo account other teams may have their own "Churn" or "ARPU" pages, and `ontology_search` can return them too. That is a good moment to show why domains and certification matter: they say which definition belongs to which data.
