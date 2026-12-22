#!/usr/bin/env bash
# =====================================================================
#  Demo Unity Ontology · Unity Ontology Demo · DESPLIEGUE COMPLETO
#  Uso:   ./deploy.sh <perfil>  
#  Requisitos: databricks CLI >= 1.0, python3 con databricks-sdk, jq
#  Idempotente: puedes relanzarlo sin romper nada.
# =====================================================================
set -euo pipefail
PROFILE="${1:?Uso: ./deploy.sh <perfil-databricks>}"
cd "$(dirname "$0")"
BASE="/Workspace/Shared/Ontology Demo - Unity Ontology"
WH=$(databricks warehouses list --profile "$PROFILE" -o json | jq -r '[.[] | select(.enable_serverless_compute==true)][0].id // .[0].id')
echo "▶ Perfil: $PROFILE · Warehouse: $WH"
bash scripts/usar_workspace.sh "$PROFILE"   # IDs de Genie/dashboard propios de este workspace

echo "▶ PASO 1 · Datos (catálogo ontology_demo, esquemas, tablas sintéticas, comentarios técnicos, claves PK/FK)"
python3 scripts/run_sql.py --profile "$PROFILE" --warehouse-id "$WH" \
  sql/01_esquemas.sql sql/02_datos_sinteticos.sql sql/03_comentarios_tecnicos.sql sql/03b_claves.sql

echo "▶ PASO 2 · Conocimiento MODELADO: metric views"
python3 scripts/run_sql.py --profile "$PROFILE" --warehouse-id "$WH" sql/04_metric_views.sql

echo "▶ PASO 2b · Knowledge graph de INSTANCIAS (ontology_demo.grafo: nodos, aristas, función impacto_incidencia)"
python3 scripts/run_sql.py --profile "$PROFILE" --warehouse-id "$WH" sql/05_grafo_conocimiento.sql

echo "▶ PASO 3 · Conocimiento APRENDIDO: notebooks de negocio (se suben a $BASE y se ejecutan)"
for d in Finanzas Clientes Red Marketing; do
  databricks workspace mkdirs "$BASE/$d" --profile "$PROFILE"
  for f in notebooks/$d/*.sql; do
    databricks workspace import "$BASE/$d/$(basename "$f" .sql)" --file "$f" --format SOURCE --language SQL --overwrite --profile "$PROFILE"
  done
done
cat > /tmp/viewo_submit.json <<EOF
{"run_name": "Unity Ontology Demo · ejecutar notebooks de conocimiento", "tasks": [
 {"task_key": "finanzas", "notebook_task": {"notebook_path": "$BASE/Finanzas/01_Manual_KPIs_Financieros", "warehouse_id": "$WH"}},
 {"task_key": "clientes", "notebook_task": {"notebook_path": "$BASE/Clientes/02_Churn_Parque_y_NPS", "warehouse_id": "$WH"}},
 {"task_key": "red", "notebook_task": {"notebook_path": "$BASE/Red/03_Disponibilidad_e_Incidencias", "warehouse_id": "$WH"}}]}
EOF
databricks jobs submit --json @/tmp/viewo_submit.json --profile "$PROFILE" -o json | jq -c '{run_id, result: .state.result_state}'

echo "▶ PASO 4 · Conocimiento APRENDIDO: queries guardadas + dashboard AI/BI"
python3 scripts/crear_queries.py --profile "$PROFILE" --warehouse-id "$WH"
python3 scripts/build_dashboard.py
if [[ -s dashboard/dashboard_id.txt ]] && databricks lakeview get "$(cat dashboard/dashboard_id.txt)" --profile "$PROFILE" >/dev/null 2>&1; then
  DID=$(cat dashboard/dashboard_id.txt)
  databricks lakeview update "$DID" --dataset-catalog ontology_demo --dataset-schema finanzas \
    --serialized-dashboard "$(cat dashboard/dashboard.json)" --profile "$PROFILE" -o json >/dev/null
else
  DID=$(databricks lakeview create --display-name "Unity Ontology Demo · Cuadro de Mando de Dirección" --warehouse-id "$WH" \
    --dataset-catalog ontology_demo --dataset-schema finanzas --serialized-dashboard "$(cat dashboard/dashboard.json)" \
    --json "{\"parent_path\": \"$BASE\"}" --profile "$PROFILE" -o json | jq -r .dashboard_id)
  echo "$DID" > dashboard/dashboard_id.txt
fi
databricks lakeview publish "$DID" --warehouse-id "$WH" --profile "$PROFILE" -o json >/dev/null
echo "  dashboard $DID publicado"

echo "▶ PASO 5 · Gobierno para Ontology Manager: dominios publicados, certificación, deprecación y Pages"
# si la cuenta no tiene sitio para 4 dominios más (límite 300), el script los omite y avisa
python3 scripts/setup_gobierno.py --profile "$PROFILE" --warehouse-id "$WH"

echo "▶ PASO 6 · Genie Agents (A baseline, A2 reglas en texto, B curado Finanzas/Clientes, C curado Red)"
python3 scripts/crear_genie_agents.py --profile "$PROFILE" --warehouse-id "$WH"

echo "▶ PASO 7 · Certificar activos del workspace (dashboard, notebooks, Genie Agents) y asignarlos a su dominio"
tag() { databricks workspace-entity-tag-assignments create-tag-assignment "$1" "$2" "$3" ${4:+--tag-value "$4"} --profile "$PROFILE" >/dev/null 2>&1 || true; }
ROOT="Unity Ontology Demo"
tag dashboards "$DID" system.certification_status certified; tag dashboards "$DID" "$ROOT"
for nb in "Finanzas/01_Manual_KPIs_Financieros:certified:Finanzas" "Clientes/02_Churn_Parque_y_NPS:certified:Clientes" \
          "Red/03_Disponibilidad_e_Incidencias:certified:Red" "Marketing/99_BORRADOR_churn_marketing_2023:deprecated:Clientes"; do
  IFS=: read -r nbp val dom <<< "$nb"
  oid=$(databricks workspace get-status "$BASE/$nbp" --profile "$PROFILE" -o json | jq -r .object_id)
  tag notebooks "$oid" system.certification_status "$val"; tag notebooks "$oid" "$ROOT/$dom"
done
for kd in B:Finanzas B:Clientes C:Red; do
  k="${kd%%:*}"; sid=$(jq -r .$k genie/space_ids.json)
  tag geniespaces "$sid" system.certification_status certified; tag geniespaces "$sid" "$ROOT/${kd##*:}"
done

echo "▶ PASO 8 · Lanzar benchmarks de los Genie Agents (tardan ~5-10 min; ver con scripts/ver_benchmarks.sh)"
for k in A A2 B C; do
  databricks genie genie-create-eval-run "$(jq -r .$k genie/space_ids.json)" --profile "$PROFILE" -o json > "genie/eval_run_$k.json"
done

echo "▶ PASO 8b · Unity Ontology desde un agente externo (MCP: ontology_list_domains, ontology_search)"
python3 scripts/ontology_mcp_demo.py --profile "$PROFILE" --skip-ask || echo "  (aviso) MCP no disponible: pip install mcp databricks-sdk"

echo "▶ PASO 9 · App 'Unity Ontology Demo · Ontology Explorer' (grafo de dominios → activos → Pages)"
python3 scripts/build_graph.py --profile "$PROFILE"
python3 scripts/build_kg_snapshot.py --profile "$PROFILE" --warehouse-id "$WH"
# la plantilla AppKit usa pnpm; si tu pnpm global es una alpha, usa pnpm 10 vía npx
PNPM_SHIM=$(mktemp -d); printf '#!/bin/bash\nexec npx -y pnpm@10 "$@"\n' > "$PNPM_SHIM/pnpm"; chmod +x "$PNPM_SHIM/pnpm"
( cd app/genie-ontology-explorer && PATH="$PNPM_SHIM:$PATH" databricks apps deploy --profile "$PROFILE" | tail -3 )
APP_URL=$(databricks apps get genie-ontology-explorer --profile "$PROFILE" -o json | jq -r .url)

HOST=$(databricks auth env --profile "$PROFILE" -o json 2>/dev/null | jq -r .env.DATABRICKS_HOST)
WSID=$(databricks current-user me --profile "$PROFILE" >/dev/null; databricks metastores current --profile "$PROFILE" -o json | jq -r .workspace_id)
echo
echo "✅ LISTO"
echo "  Genie One ............ $HOST/one?o=$WSID"
echo "  Dashboard ............ $HOST/dashboardsv3/$DID/published"
echo "  Agente A (baseline) .. $HOST/genie/rooms/$(jq -r .A genie/space_ids.json)"
echo "  Agente A2 (texto) .... $HOST/genie/rooms/$(jq -r .A2 genie/space_ids.json)"
echo "  Agente B (curado) .... $HOST/genie/rooms/$(jq -r .B genie/space_ids.json)"
echo "  Agente C (red) ....... $HOST/genie/rooms/$(jq -r .C genie/space_ids.json)"
echo "  Ontology Manager ..... $HOST/discover?o=$WSID  (pestaña Ontology)"
echo "  Ontology Explorer .... $APP_URL"
echo "  Grafo de instancias .. $APP_URL/?vista=instancias"
echo "  Notebooks/queries .... $HOST/browse/folders (Shared/Ontology Demo - Unity Ontology)"
