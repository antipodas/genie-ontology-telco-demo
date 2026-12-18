#!/usr/bin/env bash
# =====================================================================
#  BORRA TODO lo creado por la demo (¡irreversible!). Pide confirmación.
#  Uso: ./limpiar.sh <perfil>
#  OJO: las Pages y los dominios son de CUENTA: si otros workspaces de la misma cuenta los usan,
#  también desaparecen en ellos al borrarlos.
# =====================================================================
set -uo pipefail
PROFILE="${1:?Uso: ./limpiar.sh <perfil>}"
cd "$(dirname "$0")"
bash scripts/usar_workspace.sh "$PROFILE"
read -r -p "Esto BORRA el catálogo ontology_demo, Genie Agents, app, dashboard, queries, Pages y dominios 'Genie Ontology Demo*'. Escribe BORRAR para continuar: " ok
[[ "$ok" == "BORRAR" ]] || { echo "Cancelado"; exit 1; }
for k in A B C; do sid=$(jq -r ".$k // empty" genie/space_ids.json 2>/dev/null); [[ -n "$sid" ]] && databricks genie trash-space "$sid" --profile "$PROFILE" && echo "agente $k borrado"; done
databricks apps delete genie-ontology-explorer --profile "$PROFILE" >/dev/null 2>&1 && echo "app borrada"
[[ -s dashboard/dashboard_id.txt ]] && databricks lakeview trash "$(cat dashboard/dashboard_id.txt)" --profile "$PROFILE" && echo "dashboard borrado"
python3 - "$PROFILE" <<'EOF'
import sys
from databricks.sdk import WorkspaceClient
w = WorkspaceClient(profile=sys.argv[1])
for q in w.queries.list():
    if (q.display_name or "").startswith("Genie Ontology Demo ·"):
        w.queries.delete(q.id); print("query borrada:", q.display_name)
pages, tok = [], None
while True:
    r = w.api_client.do("GET", "/api/2.0/knowledge/pages", query={"page_token": tok} if tok else None)
    pages += r.get("pages", []); tok = r.get("next_page_token")
    if not tok: break
for p in pages:
    if "(Genie Ontology Demo)" in p.get("display_name", ""):
        w.api_client.do("DELETE", f"/api/2.0/knowledge/pages/{p['name'].split('/')[1]}"); print("page borrada:", p["display_name"])
doms = w.api_client.do("GET", "/api/2.0/domains").get("domains", [])
for d in sorted([d for d in doms if d["tag_key"].startswith("Genie Ontology Demo")], key=lambda d: -d["tag_key"].count("/")):
    w.api_client.do("DELETE", f"/api/2.0/domains/{d['domain_id']}"); print("dominio borrado:", d["tag_key"])
EOF
databricks experimental aitools tools query "DROP CATALOG IF EXISTS ontology_demo CASCADE" --profile "$PROFILE" && echo "catálogo borrado"
for t in "Genie Ontology Demo/Finanzas" "Genie Ontology Demo/Clientes" "Genie Ontology Demo/Red" "Genie Ontology Demo"; do
  databricks tag-policies delete-tag-policy "$t" --profile "$PROFILE" && echo "tag policy borrada: $t"
done
databricks workspace delete "/Workspace/Shared/Ontology Demo - Genie Ontology" --recursive --profile "$PROFILE" && echo "carpeta borrada"
rm -f "genie/$(readlink genie/space_ids.json)" "dashboard/$(readlink dashboard/dashboard_id.txt)"
