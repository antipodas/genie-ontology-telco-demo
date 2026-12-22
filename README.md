# Unity Ontology demo: a telco that teaches its AI the business

An LLM can write good SQL and still get the business numbers wrong. It does not know that a telco's churn leaves out non-payment cancellations, that ARPU leaves out device sales and IoT lines, or that a planning rate for 2024 lives in a Finance notebook and not in the rates table.

This demo shows the gap and how to close it with [Unity Ontology](https://docs.databricks.com/aws/en/unity-ontology/) (formerly Genie Ontology) and its control plane, **Ontology Manager**. The same questions go to an agent that only sees raw tables, to one that gets the business rules written as text, and to agents that see the governed context: certified metric views, glossary pages, domains, keys and the knowledge learned from notebooks and dashboards. The difference is measured with Genie benchmarks, not with impressions.

The telco (Viewo Telecom) is fictional, the competitors are invented, and every dataset is synthetic.

## The business traps

Each trap is a rule that cannot be inferred by looking at the tables:

| Question | Naive answer | Official definition | Why |
|---|---|---|---|
| ARPU 2024 | Total revenue over all lines | Service revenue only | Device sales, fees, M2M/IoT lines and internal test accounts are excluded. |
| Monthly churn 2025 | All disconnections | Voluntary disconnections only | Non-payment, prepaid to postpaid migrations and owner changes are reported separately. |
| Audiovisual Fund levy for 2024 planning | The rate in the levies table | The planning rate in the Finance notebook | The table only stores the rate in force today. |
| Billing 2024 | Legacy extract total | Net of VAT, without duplicates | The legacy SAP BW extract includes VAT and a duplicated month. It is deprecated, and it names every column differently. |
| NPS 2025 | Average of scores | Promoters minus detractors | NPS is a difference of percentages, not a mean. |

## Where the business context lives

Everything lives in Unity Catalog. There is no separate layer for the agent to read, and each piece has one job:

| Layer | In this demo | What it tells the agent |
|---|---|---|
| Table and column comments | `sql/03_technical_comments.sql` | What a column is. Deliberately technical, with no business rules. |
| Primary and foreign keys | `sql/03b_keys.sql` (11 PKs, 12 FKs) | How raw tables join, instead of guessing from column names. |
| Certified metric views | `sql/04_metric_views.sql` | The one definition of each KPI, with filters, synonyms and formats. `MEASURE()` returns the same number to every consumer. |
| Domains | Unity Ontology Demo › Finance, Customers, Network | Who owns what. Schemas, notebooks, dashboards and Genie agents are assigned to a domain. |
| Pages | 8 glossary pages, one per business term | The official definition and synonyms of each term, and which asset is the certified source. |
| Certification | `system.certification_status` on tables, notebooks, dashboard and agents | Which source wins. The legacy extract and an old Marketing draft notebook are deprecated. |
| Learned knowledge | Notebooks, saved queries and the dashboard | Rules that nobody modeled (the 2024 planning rates), picked up automatically as ontology snippets. |

When modeled and learned knowledge disagree (the deprecated Marketing notebook still uses an older churn definition), the modeled layer wins.

## What is in the box

- **Data:** synthetic tables in one schema per business domain (`customers`, `finance`, `network`, `reference`), a deprecated `legacy` schema and a `graph` schema. Generation is deterministic (`hash()`), so a rerun produces the same numbers. About 40,000 customers and 2.3 million billing rows.
- **Ontology Manager setup:** published domains with icons and owners, pages, certification and domain tags on every asset, so the domain view in Discover → Ontology is complete after one run.
- **Four Genie agents**, created with the Genie Agents API (`/api/2.0/genie/agents`):
  - **A · Baseline:** raw tables, no instructions.
  - **A2 · Rules as text:** the same raw tables plus every business rule written as instructions.
  - **B · Finance and Customers:** curated, certified metric views only.
  - **C · Network:** curated for the network domain, with the knowledge graph as a SQL function.
- **Benchmarks:** A, A2 and B answer the same 15 questions; C has 10 network questions.
- **Genie One and MCP:** `scripts/ontology_mcp_demo.py` reads the same context from outside Databricks through the Unity Ontology MCP tools (`ontology_list_domains`, `ontology_search`) and asks Genie One end to end.
- **AI/BI dashboard and saved queries** built on the same metric views.
- **Knowledge graph:** nodes and edges for customers, lines, cells and incidents in `ontology_demo.graph`, with an `incident_impact()` function.
- **Ontology Explorer:** a Databricks App (AppKit, React, TypeScript) that complements Ontology Manager with a relations view between assets and the instance graph.

## Layout

```
.
├── deploy.sh / cleanup.sh          Deploy everything (idempotent) / delete everything
├── sql/                            01 schemas · 02 synthetic data · 03 technical comments
│                                   03b keys · 04 metric views · 05 knowledge graph
├── notebooks/                      Learned business rules (Finance, Customers, Network, deprecated Marketing draft)
├── scripts/
│   ├── run_sql.py                  Runs SQL files on a warehouse
│   ├── setup_governance.py         Domains, pages, certification and deprecation (REST API)
│   ├── create_genie_agents.py      Genie agents A, A2, B and C with their benchmarks (Genie Agents API)
│   ├── create_queries.py           Saved queries
│   ├── build_dashboard.py          AI/BI dashboard definition
│   ├── ontology_mcp_demo.py        Unity Ontology from an external agent (MCP)
│   ├── build_graph.py / build_kg_snapshot.py   Snapshots for the app
│   └── show_benchmarks.sh / demo_questions.sh / use_workspace.sh
├── docs/walkthrough-for-beginners.md   What you see and how to explain it, with screenshots
├── docs/ontology-manager.md        Demo script in Ontology Manager, step by step
├── docs/import/                    Document for the "Import knowledge" step
├── genie/agent_*.json              Definitions of agents A, A2, B and C (Genie Agents API format)
├── dashboard/dashboard.json        Serialized AI/BI dashboard
└── app/ontology-explorer/          Databricks App (AppKit: React, TypeScript, Express)
```

## Deploy

### Prerequisites

- Databricks CLI 1.0 or later (tested with 1.20.0), authenticated with a profile: `databricks auth login --host <your-workspace-url> --profile <profile>`.
- Python 3 with `databricks-sdk` and `mcp` (`pip install databricks-sdk mcp`), `jq`, and Node.js 20 or later. The app uses pnpm 10; the deploy script runs it through `npx`, so your global pnpm does not matter.
- A workspace with Unity Catalog, a serverless SQL warehouse (the script picks the first serverless one) and Databricks Apps. Serverless compute for jobs is not needed: the notebooks run on the SQL warehouse.
- Permission to create a catalog, domains and pages (`MANAGE DOMAIN` or `MANAGE DISCOVER`), Genie agents, a dashboard and an app. For the MCP step: `EXECUTE` on `system.ai.genie_one_mcp`.

The script creates the catalog `ontology_demo` if the metastore has a default storage location. If it does not, create the catalog with a `storage_root` first.

### What it costs while it sits there

| Object | Bills while idle? |
|---|---|
| Ontology Explorer app (only with `--with-app`) | **Yes**, every hour it runs. Stop it with `./cleanup.sh <profile> --stop-only`. |
| SQL warehouse | Only while running. The demo reuses yours and never creates one; set its auto stop to 10 minutes or less. |
| Catalog `ontology_demo` | Storage only, a few MB of synthetic data (cents per month). |
| Genie agents, pages, domains, dashboard, queries, notebooks | No. They cost nothing until someone runs a query, and then the warehouse bills. |

If you will leave it deployed, set a budget alert in the account console (Usage, Budgets) so a forgotten workspace cannot bill quietly for a month.

### Run

```bash
bash deploy.sh <profile>
```

The script runs these steps:

1. Data: schemas, synthetic tables, technical comments, primary and foreign keys.
2. Certified metric views (`mv_revenue`, `mv_churn`, `mv_nps`, `mv_network_availability`) and the knowledge graph.
3. Learned knowledge: the business notebooks run as a job on the SQL warehouse, plus saved queries and the AI/BI dashboard.
4. Governance for Ontology Manager: published domains, pages, certification and deprecation.
5. Genie agents A, A2, B and C, certified and assigned to their domains.
6. Benchmarks for the four agents (5 to 10 minutes in the background; `scripts/show_benchmarks.sh <profile>`).
7. Unity Ontology through MCP.
8. The Ontology Explorer app.

It prints the links at the end, including Ontology Manager. Expect 20 to 30 minutes.

### Results

Measured on an Azure Databricks workspace on 22 December 2026, deployed from scratch with `deploy.sh`. Every agent answers the same questions; the Genie benchmark judge compares each answer with the expected SQL result.

| Agent | What it sees | Correct |
|---|---|---|
| A · Baseline | Raw tables only | **0 / 15** |
| A2 · Rules as text | Raw tables plus every business rule written as instructions | **11 / 15** |
| B · Finance and Customers | Certified metric views | **15 / 15** |
| C · Network | Network metric view, keys and the knowledge graph | **10 / 10** |

Writing the rules down gets you most of the way. Making them the certified definition gets you the rest, and it is the same number in every dashboard and agent.

Genie One, which sees the whole ontology, answered the trap questions with the official definitions and cited its sources: ARPU 2024 €28.62 from the certified metric view, monthly churn 2025 0.65 % with the Churn page, 2024 billing €21.16 M net of VAT from the official source (not the deprecated SAP extract), NPS as promoters minus detractors with the NPS page. The one rule that only exists in a notebook (the 2024 planning rate of the CNMC levy) is not answered until Unity Ontology has learned it from the notebook, which runs in the background; publishing it as a page with Import knowledge makes it available right away. Example answers are saved by `scripts/demo_questions.sh` in `evidence/`.

**Domains are account-level objects**, and an account has a limit of 300. Before creating anything, `setup_governance.py` counts the domains in the account. If there is no room for the four demo domains it skips domains and pages, says so, and carries on with everything else, so the run never hangs. `cleanup.sh` deletes only the objects whose names start with `Unity Ontology Demo`.

**The ontology is shared by the whole account.** In a shared account other demos may have their own "Churn" page. That is what domains and certification are for: they tell an agent which definition belongs to which data, and which source to trust.

### Other commands

```bash
scripts/show_benchmarks.sh <profile>                  # Scores of agents A, A2, B and C
scripts/demo_questions.sh <profile>                   # Trap questions sent to Genie One (answers saved in evidence/)
python3 scripts/ontology_mcp_demo.py --profile <profile>   # Unity Ontology from an external agent
python3 scripts/build_graph.py --profile <profile>    # Refresh the explorer snapshot
```

### Clean up

```bash
./cleanup.sh <profile> --dry-run     # Read only: what is still there and what bills while idle
./cleanup.sh <profile> --stop-only   # Stop the app, keep everything else
./cleanup.sh <profile>               # Delete everything the demo created (type DELETE to confirm, or pass --yes)
```

The teardown finds every object by its demo name (the `ontology_demo` catalog, the `ontology-explorer` app and anything named `Unity Ontology Demo`), so it works from a fresh clone or after a deploy that stopped half way. After deleting it checks again and exits with an error if anything is left. It never deletes your SQL warehouse.

## Demo walkthrough

New to Databricks? Start with [docs/walkthrough-for-beginners.md](docs/walkthrough-for-beginners.md): the concepts in plain English and what you see on each screen.

![Ontology Manager showing the demo domain](docs/img/01-ontology-manager-domain.png)

For the full demo script see [docs/ontology-manager.md](docs/ontology-manager.md): the domain view, pages, learned knowledge and the conflict with the deprecated notebook, health metrics, the review queue, Import knowledge and the MCP step.

## Run the Ontology Explorer locally

```bash
cd app/ontology-explorer
cp .env.example .env          # set DATABRICKS_HOST
pnpm install
pnpm run dev
```

The explorer reads the static snapshot in `client/public`. Rebuild it with `scripts/build_graph.py` and `scripts/build_kg_snapshot.py` when the workspace changes. Snapshot links use the placeholder `https://<your-workspace-host>`, so the committed snapshot does not reveal a workspace.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| "No room for the demo domains" in step 4 | The account has reached its limit of 300 domains. Delete domains you do not use and run `python3 scripts/setup_governance.py --profile <profile>` again. |
| Ontology Manager shows the domain but no snippets | Learned knowledge is ingested in the background after the notebooks, queries and dashboard exist. Check Admin → Databricks sources in Ontology Manager for the last ingestion. |
| `ontology_search` does not return the demo pages | New pages take a while to be indexed. Run the MCP script again later. |
| Health metrics are empty | They count Genie One conversations from the last 30 days. Run `scripts/demo_questions.sh <profile>` and wait a few minutes. |
| The MCP step fails with a permission error | Grant `EXECUTE` on `system.ai.genie_one_mcp`, `USE CATALOG` on `system` and `USE SCHEMA` on `system.ai`. |
| `databricks apps deploy` fails at the typecheck | Run `pnpm install` inside the app and check the errors. `deploy.sh` uses pnpm 10 through `npx`. |
| The app upload is very slow | The local `node_modules` folder is part of the upload. It is rebuilt on the platform, so you can remove it first. |

## Notes

- The Genie benchmark numbers depend on the model and on indexing time.
- `genie/space_ids.json`, the benchmark results and the workspace-specific state files are generated at run time and are ignored by git.
- `create_genie_agents.py --legacy-api` creates the agents with the older `/api/2.0/genie/spaces` endpoint and `serialized_space`.

Company names are fictional and every dataset is synthetic.

## License

Apache License 2.0. See [LICENSE](LICENSE). Copyright 2026 Pedro Algaba.
