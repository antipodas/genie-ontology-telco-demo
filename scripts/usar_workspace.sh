#!/usr/bin/env bash
# Apunta los ficheros de estado (IDs de Genie, benchmarks y dashboard) al workspace del perfil.
# Cada workspace guarda los suyos en genie/ws_<id>/ y dashboard/ws_<id>/; los ficheros de siempre
# (genie/space_ids.json, genie/eval_run_X.json, dashboard/dashboard_id.txt) son enlaces al activo.
# Uso: scripts/usar_workspace.sh <perfil>
set -euo pipefail
PROFILE="${1:?perfil}"
cd "$(dirname "$0")/.."
WSID=$(databricks metastores current --profile "$PROFILE" -o json | jq -r .workspace_id)
mkdir -p "genie/ws_$WSID" "dashboard/ws_$WSID"
for f in space_ids.json eval_run_A.json eval_run_A2.json eval_run_B.json eval_run_C.json; do
  [ -e "genie/$f" ] && [ ! -L "genie/$f" ] && { echo "✗ genie/$f es un fichero normal: muévelo a genie/ws_<id>/ antes" >&2; exit 1; }
  ln -sfn "ws_$WSID/$f" "genie/$f"
done
[ -e dashboard/dashboard_id.txt ] && [ ! -L dashboard/dashboard_id.txt ] && { echo "✗ dashboard/dashboard_id.txt es un fichero normal" >&2; exit 1; }
ln -sfn "ws_$WSID/dashboard_id.txt" dashboard/dashboard_id.txt
echo "▶ Estado apuntando al workspace $WSID (perfil $PROFILE)"
