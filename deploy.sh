#!/usr/bin/env bash
# =====================================================================
#  Unity Ontology Demo · FULL DEPLOYMENT
#  Usage:   ./deploy.sh <profile> [--with-app]
#           --with-app also deploys the optional Ontology Explorer app (instance graph and relations view)
#  Requirements: databricks CLI >= 1.0, python3 with databricks-sdk, jq
#  Idempotent: you can run it again without breaking anything.
# =====================================================================
set -euo pipefail
PROFILE="${1:?Usage: ./deploy.sh <databricks-profile> [--with-app]}"
WITH_APP=false; [[ "${2:-}" == "--with-app" ]] && WITH_APP=true
cd "$(dirname "$0")"
BASE="/Workspace/Shared/Unity Ontology Demo"
WH=$(databricks warehouses list --profile "$PROFILE" -o json | jq -r '[.[] | select(.enable_serverless_compute==true)][0].id // .[0].id')
echo "▶ Profile: $PROFILE · Warehouse: $WH"
bash scripts/use_workspace.sh "$PROFILE"   # Genie and dashboard IDs specific to this workspace

echo "▶ STEP 1 · Data (catalog ontology_demo, schemas, synthetic tables, technical comments, PK/FK keys)"
python3 scripts/run_sql.py --profile "$PROFILE" --warehouse-id "$WH" \
  sql/01_schemas.sql sql/02_synthetic_data.sql sql/03_technical_comments.sql sql/03b_keys.sql

echo "▶ STEP 2 · MODELED knowledge: metric views"
python3 scripts/run_sql.py --profile "$PROFILE" --warehouse-id "$WH" sql/04_metric_views.sql

echo "▶ STEP 2b · INSTANCE knowledge graph (ontology_demo.graph: nodes, edges, function incident_impact)"
python3 scripts/run_sql.py --profile "$PROFILE" --warehouse-id "$WH" sql/05_knowledge_graph.sql

echo "▶ STEP 3 · LEARNED knowledge: business notebooks (uploaded to $BASE and executed)"
for d in Finance Customers Network Marketing; do
  databricks workspace mkdirs "$BASE/$d" --profile "$PROFILE"
  for f in notebooks/$d/*.sql; do
    databricks workspace import "$BASE/$d/$(basename "$f" .sql)" --file "$f" --format SOURCE --language SQL --overwrite --profile "$PROFILE"
  done
done
cat > /tmp/viewo_submit.json <<EOF
{"run_name": "Unity Ontology Demo · run knowledge notebooks", "tasks": [
 {"task_key": "finance", "notebook_task": {"notebook_path": "$BASE/Finance/01_Financial_KPI_Handbook", "warehouse_id": "$WH"}},
 {"task_key": "customers", "notebook_task": {"notebook_path": "$BASE/Customers/02_Churn_Base_and_NPS", "warehouse_id": "$WH"}},
 {"task_key": "network", "notebook_task": {"notebook_path": "$BASE/Network/03_Availability_and_Incidents", "warehouse_id": "$WH"}}]}
EOF
databricks jobs submit --json @/tmp/viewo_submit.json --profile "$PROFILE" -o json | jq -c '{run_id, result: .state.result_state}'

echo "▶ STEP 4 · LEARNED knowledge: saved queries + AI/BI dashboard"
python3 scripts/create_queries.py --profile "$PROFILE" --warehouse-id "$WH"
python3 scripts/build_dashboard.py
if [[ -s dashboard/dashboard_id.txt ]] && databricks lakeview get "$(cat dashboard/dashboard_id.txt)" --profile "$PROFILE" >/dev/null 2>&1; then
  DID=$(cat dashboard/dashboard_id.txt)
  databricks lakeview update "$DID" --dataset-catalog ontology_demo --dataset-schema finance \
    --serialized-dashboard "$(cat dashboard/dashboard.json)" --profile "$PROFILE" -o json >/dev/null
else
  DID=$(databricks lakeview create --display-name "Unity Ontology Demo · Executive Dashboard" --warehouse-id "$WH" \
    --dataset-catalog ontology_demo --dataset-schema finance --serialized-dashboard "$(cat dashboard/dashboard.json)" \
    --json "{\"parent_path\": \"$BASE\"}" --profile "$PROFILE" -o json | jq -r .dashboard_id)
  echo "$DID" > dashboard/dashboard_id.txt
fi
databricks lakeview publish "$DID" --warehouse-id "$WH" --profile "$PROFILE" -o json >/dev/null
echo "  dashboard $DID published"

echo "▶ STEP 5 · Governance for the Ontology Manager: published domains, certification, deprecation and Pages"
# if the account has no room for 4 more domains (limit 300), the script skips them and warns
python3 scripts/setup_governance.py --profile "$PROFILE" --warehouse-id "$WH"

echo "▶ STEP 6 · Genie Agents (A baseline, A2 rules as text, B curated Finance/Customers, C curated Network)"
python3 scripts/create_genie_agents.py --profile "$PROFILE" --warehouse-id "$WH"

echo "▶ STEP 7 · Certify the workspace assets (dashboard, notebooks, Genie Agents) and assign them to their domain"
tag() { databricks workspace-entity-tag-assignments create-tag-assignment "$1" "$2" "$3" ${4:+--tag-value "$4"} --profile "$PROFILE" >/dev/null 2>&1 || true; }
ROOT="Unity Ontology Demo"
tag dashboards "$DID" system.certification_status certified; tag dashboards "$DID" "$ROOT"
for nb in "Finance/01_Financial_KPI_Handbook:certified:Finance" "Customers/02_Churn_Base_and_NPS:certified:Customers" \
          "Network/03_Availability_and_Incidents:certified:Network" "Marketing/99_DRAFT_marketing_churn_2023:deprecated:Customers"; do
  IFS=: read -r nbp val dom <<< "$nb"
  oid=$(databricks workspace get-status "$BASE/$nbp" --profile "$PROFILE" -o json | jq -r .object_id)
  tag notebooks "$oid" system.certification_status "$val"; tag notebooks "$oid" "$ROOT/$dom"
done
for kd in B:Finance B:Customers C:Network; do
  k="${kd%%:*}"; sid=$(jq -r .$k genie/space_ids.json)
  tag geniespaces "$sid" system.certification_status certified; tag geniespaces "$sid" "$ROOT/${kd##*:}"
done

echo "▶ STEP 8 · Launch the Genie Agent benchmarks (they take ~5-10 min; check them with scripts/show_benchmarks.sh)"
for k in A A2 B C; do
  databricks genie genie-create-eval-run "$(jq -r .$k genie/space_ids.json)" --profile "$PROFILE" -o json > "genie/eval_run_$k.json"
done

echo "▶ STEP 8b · Unity Ontology from an external agent (MCP: ontology_list_domains, ontology_search)"
python3 scripts/ontology_mcp_demo.py --profile "$PROFILE" --skip-ask || echo "  (warning) MCP not available: pip install mcp databricks-sdk"

APP_URL=""
if $WITH_APP; then
  echo "▶ STEP 9 · Optional app 'Viewo Telecom · Ontology Explorer' (instance graph and relations view)"
  python3 scripts/build_graph.py --profile "$PROFILE"
  python3 scripts/build_kg_snapshot.py --profile "$PROFILE" --warehouse-id "$WH"
  # the AppKit template uses pnpm; if your global pnpm is an alpha, use pnpm 10 via npx
  PNPM_SHIM=$(mktemp -d); printf '#!/bin/bash\nexec npx -y pnpm@10 "$@"\n' > "$PNPM_SHIM/pnpm"; chmod +x "$PNPM_SHIM/pnpm"
  ( cd app/ontology-explorer && PATH="$PNPM_SHIM:$PATH" databricks apps deploy --profile "$PROFILE" | tail -3 )
  APP_URL=$(databricks apps get ontology-explorer --profile "$PROFILE" -o json | jq -r .url)
else
  echo "▶ STEP 9 · Optional app skipped (Ontology Manager is the main view; run with --with-app to add the instance graph)"
fi

HOST=$(databricks auth env --profile "$PROFILE" -o json 2>/dev/null | jq -r .env.DATABRICKS_HOST)
WSID=$(databricks current-user me --profile "$PROFILE" >/dev/null; databricks metastores current --profile "$PROFILE" -o json | jq -r .workspace_id)
echo
echo "✅ DONE"
echo "  Genie One ............ $HOST/one?o=$WSID"
echo "  Dashboard ............ $HOST/dashboardsv3/$DID/published"
echo "  Agent A (baseline) ... $HOST/genie/rooms/$(jq -r .A genie/space_ids.json)"
echo "  Agent A2 (text) ...... $HOST/genie/rooms/$(jq -r .A2 genie/space_ids.json)"
echo "  Agent B (curated) .... $HOST/genie/rooms/$(jq -r .B genie/space_ids.json)"
echo "  Agent C (network) .... $HOST/genie/rooms/$(jq -r .C genie/space_ids.json)"
echo "  Ontology Manager ..... $HOST/discover/ontology?o=$WSID"
if [[ -n "$APP_URL" ]]; then
  echo "  Ontology Explorer .... $APP_URL"
  echo "  Instance graph ....... $APP_URL/?view=instances"
fi
echo "  Notebooks/queries .... $HOST/browse/folders (Shared/Unity Ontology Demo)"
