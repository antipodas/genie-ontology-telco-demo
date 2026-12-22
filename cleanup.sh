#!/usr/bin/env bash
# =====================================================================
#  DELETES everything created by the demo (IRREVERSIBLE!). Asks for confirmation.
#  Usage: ./cleanup.sh <profile>
#  NOTE: Pages and domains belong to the ACCOUNT: if other workspaces in the same account use them,
#  they also disappear there when deleted.
# =====================================================================
set -uo pipefail
PROFILE="${1:?Usage: ./cleanup.sh <profile>}"
cd "$(dirname "$0")"
bash scripts/use_workspace.sh "$PROFILE"
read -r -p "This DELETES the ontology_demo catalog, Genie Agents, app, dashboard, queries, Pages and 'Unity Ontology Demo*' domains. Type DELETE to continue: " ok
[[ "$ok" == "DELETE" ]] || { echo "Cancelled"; exit 1; }
for k in A A2 B C; do sid=$(jq -r ".$k // empty" genie/space_ids.json 2>/dev/null); [[ -n "$sid" ]] && databricks genie trash-space "$sid" --profile "$PROFILE" && echo "agent $k deleted"; done
databricks apps delete ontology-explorer --profile "$PROFILE" >/dev/null 2>&1 && echo "app deleted"
[[ -s dashboard/dashboard_id.txt ]] && databricks lakeview trash "$(cat dashboard/dashboard_id.txt)" --profile "$PROFILE" && echo "dashboard deleted"
python3 - "$PROFILE" <<'EOF'
import sys
from databricks.sdk import WorkspaceClient
w = WorkspaceClient(profile=sys.argv[1])
for q in w.queries.list():
    if (q.display_name or "").startswith("Unity Ontology Demo ·"):
        w.queries.delete(q.id); print("query deleted:", q.display_name)
pages, tok = [], None
while True:
    r = w.api_client.do("GET", "/api/2.0/knowledge/pages", query={"page_token": tok} if tok else None)
    pages += r.get("pages", []); tok = r.get("next_page_token")
    if not tok: break
for p in pages:
    if "(Unity Ontology Demo)" in p.get("display_name", ""):
        w.api_client.do("DELETE", f"/api/2.0/knowledge/pages/{p['name'].split('/')[1]}"); print("page deleted:", p["display_name"])
doms, tok = [], None   # the account can have hundreds of domains: read every page
while True:
    r = w.api_client.do("GET", "/api/2.0/domains", query={"page_token": tok} if tok else None)
    doms += r.get("domains", []); tok = r.get("next_page_token")
    if not tok: break
ROOT = "Unity Ontology Demo"
mine = [d for d in doms if d["tag_key"] == ROOT or d["tag_key"].startswith(ROOT + "/")]
for d in sorted(mine, key=lambda d: -d["tag_key"].count("/")):   # subdomains first
    w.api_client.do("DELETE", f"/api/2.0/domains/{d['domain_id']}"); print("domain deleted:", d["tag_key"])
EOF
databricks experimental aitools tools query "DROP CATALOG IF EXISTS ontology_demo CASCADE" --profile "$PROFILE" && echo "catalog deleted"
for t in "Unity Ontology Demo/Finance" "Unity Ontology Demo/Customers" "Unity Ontology Demo/Network" "Unity Ontology Demo"; do
  databricks tag-policies delete-tag-policy "$t" --profile "$PROFILE" && echo "tag policy deleted: $t"
done
databricks workspace delete "/Workspace/Shared/Unity Ontology Demo" --recursive --profile "$PROFILE" && echo "folder deleted"
rm -f "genie/$(readlink genie/space_ids.json)" "dashboard/$(readlink dashboard/dashboard_id.txt)"
