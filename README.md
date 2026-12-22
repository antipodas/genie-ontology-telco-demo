# Genie Ontology demo: a telco that teaches its AI the business

An LLM can write good SQL and still get the business numbers wrong. It does not know that a telco's churn leaves out non-payment cancellations, that ARPU leaves out device sales and IoT lines, or that a planning rate for 2024 lives in a Finance notebook and not in the rates table.

This demo shows the gap and how to close it. The same questions go to an agent that only sees raw tables, and to agents that see the business context (certified metric views, glossary pages, learned rules from notebooks and dashboards). The difference is measured with benchmarks, not with impressions. A small Databricks App draws the resulting ontology as a graph of domains, assets and relations.

The telco is fictional (Genie Ontology Demo), the competitors are invented, and every dataset is synthetic. Company names are fictional and every dataset is synthetic.

## The business traps

Each trap is a rule that cannot be inferred by looking at the tables:

| Question | Naive answer | Official definition | Why |
|---|---|---|---|
| ARPU 2024 | Total revenue over all lines | Service revenue only | Device sales, fees and M2M/IoT lines and internal test accounts are excluded. |
| Monthly churn 2025 | All cancellations | Voluntary cancellations only | Non-payment, migrations and holder changes are reported separately. |
| Audiovisual fund rate for 2024 planning | The rate in the rates table | The rate used in the Finance planning notebook | The table only stores the rate in force today. |
| Billing 2024 | Legacy extract total | Net of VAT, without duplicates | The legacy SAP BW extract includes VAT and a duplicated month. It is deprecated. |
| NPS 2025 | Average of scores | Promoters minus detractors | NPS is a difference of percentages, not a mean. |

## What is in the box

- **Data (Unity Catalog):** synthetic tables in one schema per business domain (`clientes`, `finanzas`, `red`, `referencia`), plus a deprecated `legacy` schema. Generation is deterministic (`hash()`), so a rerun produces the same numbers.
- **Governed KPIs:** metric views (`mv_ingresos`, `mv_churn`, `mv_nps`, `mv_disponibilidad_red`) define each KPI once, in YAML, with its filters and synonyms. `MEASURE()` returns the same number to every consumer.
- **Learned knowledge:** business notebooks (Finance, Customers, Network) that document how the numbers are calculated, and a deprecated draft notebook with an older churn definition, so the conflict is visible.
- **Modelled knowledge:** domains and glossary pages, plus certified and deprecated tags on tables, dashboards, notebooks and agents.
- **Three Genie agents:** A is the baseline with raw tables and no instructions, B is curated for Finance and Customers, C is curated for the network.
- **Genie One:** the business-wide assistant that uses the context above.
- **AI/BI dashboard:** an executive view built from the same metric views.
- **Knowledge graph tables:** nodes and edges for lines, network cells and incidents in `ontology_demo.grafo`, with an impact function for incidents.
- **Ontology Explorer:** a Databricks App (AppKit, React, TypeScript) that draws domains, assets and relations from a static snapshot (`client/public/graph.json` and `kg.json`).

Features used: Genie Agents, Genie One, metric views, Unity Catalog domains and pages, certification tags and AI/BI dashboards. Check the Databricks documentation for availability in your cloud and region.

## Layout

```
.
├── deploy.sh / limpiar.sh          Deploy everything (idempotent) / delete everything
├── sql/                            01 schemas · 02 synthetic data · 03 technical comments
│                                   04 metric views · 05 knowledge graph
├── notebooks/                      Learned business rules (Finance, Customers, Network, deprecated draft)
├── scripts/
│   ├── run_sql.py                  Runs SQL files on a warehouse
│   ├── crear_queries.py            Saved queries
│   ├── build_dashboard.py          Builds the AI/BI dashboard definition
│   ├── setup_gobierno.py           Domains, certification, deprecation and pages (REST API)
│   ├── crear_genie_agents.py       Creates the three Genie agents and their benchmarks
│   ├── build_graph.py              Snapshot of the ontology for the app
│   ├── build_kg_snapshot.py        Snapshot of the knowledge graph for the app
│   └── ver_benchmarks.sh / preguntas_demo.sh / usar_workspace.sh
├── genie/space_*.json              Serialized definitions of agents A, B and C
├── dashboard/dashboard.json        Serialized AI/BI dashboard
└── app/genie-ontology-explorer/             Databricks App (AppKit: React, TypeScript, Express)
```

Spanish is used for the data, notebooks, SQL comments and UI on purpose: the scenario is a Spanish telco. The scripts and this README are the English entry points.

## Deploy

### Prerequisites

- Databricks CLI 1.0 or later (tested with 1.20.0), authenticated with a profile: `databricks auth login --host <your-workspace-url> --profile <profile>`.
- Python 3 with `databricks-sdk` (`pip install databricks-sdk`), `jq`, and Node.js 20 or later. The app uses pnpm 10; the deploy script runs it through `npx`, so your global pnpm does not matter. The app lockfile (`app/genie-ontology-explorer/pnpm-lock.yaml`) is committed and the platform build uses it, so keep it in sync when you change dependencies (`pnpm install`).
- Permission to create a catalog, jobs, a dashboard, Genie spaces and an app. A serverless SQL warehouse in the workspace (the script picks the first serverless one).

The script creates the catalog `ontology_demo` itself if the metastore has a default storage location. If it does not, create the catalog with a `storage_root` first (see the Databricks documentation for `catalogs create`).

### Run

```bash
bash deploy.sh <profile>      # or chmod +x deploy.sh once and run ./deploy.sh <profile>
```

The script runs these steps:

1. Data: schemas and synthetic tables in `ontology_demo` (about 40,000 synthetic customers, deterministic `hash()` so reruns give the same numbers).
2. Metric views (`mv_ingresos`, `mv_churn`, `mv_nps`, `mv_disponibilidad_red`).
3. Knowledge graph tables (`ontology_demo.grafo`).
4. Learned business notebooks, submitted as a serverless SQL job, plus saved queries and the AI/BI dashboard.
5. Governance: certification and deprecation tags on tables, and the account-level domains and pages. See the note below.
6. Three Genie agents (A baseline, B curated for Finance and Customers, C curated for the network).
7. Certification tags on the dashboard, notebooks and Genie agents.
8. Benchmarks for the three agents (runs in the background, 5 to 10 minutes; see `scripts/ver_benchmarks.sh`).
9. The Ontology Explorer app (`genie-ontology-explorer`). It validates the project (typecheck, lint, build), uploads it, deploys it and prints the links.

Expect roughly 20 to 30 minutes for the whole run on serverless compute.

Verified on an Azure Databricks workspace (shared with other demos; the benchmarks are the measured proof of the demo): the three agents scored **A 0/15**, **B 15/15** and **C 3/3** correct answers. Genie agent B answers "ARPU 2025" from the certified metric view `ontology_demo.finanzas.mv_ingresos` with `MEASURE(ARPU)`, and the explorer serves `graph.json` and `kg.json` from the app URL. The notebook job and the app build take most of the time.

**Domains and pages.** Discover domains are account-level objects and an account has a limit of 300. If the account is full, creating a domain fails and the script hangs while the SDK retries. `deploy.sh` therefore passes `--skip-domains` to `scripts/setup_gobierno.py`, which skips domains and pages and keeps everything else. Remove that flag if your account has room for the `Genie Ontology Demo` domains. Domains and pages are shared by the whole account, so `limpiar.sh` deletes only the objects whose names start with `Genie Ontology Demo`.

Other commands:

```bash
scripts/ver_benchmarks.sh <profile>        # Score of agents A, B and C
scripts/preguntas_demo.sh <profile>        # Trap questions sent to Genie One (answers are saved locally)
python3 scripts/build_graph.py --profile <profile>   # Refresh the graph snapshot
(cd app/genie-ontology-explorer && databricks apps deploy --profile <profile>)   # Redeploy the app
./limpiar.sh <profile>                     # Delete everything the demo created (asks for confirmation)
```

The workspace host comes from your profile. Snapshot files written by the build scripts use the placeholder `https://<your-workspace-host>` in their links, so the committed snapshot does not reveal a workspace.

## Run the Ontology Explorer locally

```bash
cd app/genie-ontology-explorer
cp .env.example .env          # set DATABRICKS_HOST
pnpm install
pnpm run dev
```

The explorer reads the static snapshot in `client/public`. Rebuild the snapshot with `scripts/build_graph.py` and `scripts/build_kg_snapshot.py` when the workspace changes.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| The run stops at "1) Dominios" and does not move | The account has reached its limit of 300 Unity Catalog domains, and the SDK keeps retrying. Run with `--skip-domains` (the default in `deploy.sh`). |
| `./deploy.sh: permission denied` | The file lost its executable bit. Use `bash deploy.sh <profile>`, or `chmod +x deploy.sh`. |
| `databricks apps deploy` fails at the typecheck | Run `pnpm install` inside the app and check the errors. `deploy.sh` runs pnpm 10 through `npx`, so a global pre-release pnpm can break the build. |
| The app upload is very slow | The local `node_modules` folder (several hundred MB after `pnpm install`) is part of the upload. It is rebuilt on the platform, so you can remove it before deploying. |
| The explorer shows "No se pudo cargar la instantánea" | The snapshot is missing or invalid. Run `python3 scripts/build_graph.py --profile <profile>` and deploy again. |
| `GRANT` or data errors in Genie | Check that the Genie agent and the app use the `ontology_demo` catalog and that the metric views exist (`sql/04_metric_views.sql`). |

## Notes

- The committed snapshot in `client/public/graph.json` comes from a full run with domains and pages (4 domains, 31 assets, 8 glossary pages, 59 relations), anonymized with `scripts/anonymize_snapshot.py`. If you deploy with `--skip-domains` (the default in `deploy.sh`) and rebuild the snapshot, your graph has the assets and incidents but no domains or pages. Run `scripts/build_graph.py` again after creating the domains to add them.
- Naming: on 17 December 2026 Databricks renamed Genie Ontology to Unity Ontology, and Ontology Manager became generally available on 16 December 2026. This demo was built before both changes, so it uses the old name.

- The Genie benchmark numbers depend on the model and on indexing time. A brand-new agent may take a while to show up in Genie One's search.
- The explorer is a demo visualization built on the public APIs. It is not the Databricks Ontology Manager.
- `genie/space_ids.json`, the benchmark results and the workspace-specific state files are generated at run time and are ignored by git.

Company names are fictional and every dataset is synthetic.

## License

Apache License 2.0. See [LICENSE](LICENSE). Copyright 2026 Pedro Algaba.
