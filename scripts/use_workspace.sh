#!/usr/bin/env bash
# Points the state files (Genie IDs, benchmarks and dashboard) at the workspace of the profile.
# Each workspace keeps its own files in genie/ws_<id>/ and dashboard/ws_<id>/; the usual files
# (genie/space_ids.json, genie/eval_run_X.json, dashboard/dashboard_id.txt) are links to the active one.
# Usage: scripts/use_workspace.sh <profile>
set -euo pipefail
PROFILE="${1:?profile}"
cd "$(dirname "$0")/.."
WSID=$(databricks metastores current --profile "$PROFILE" -o json | jq -r .workspace_id)
mkdir -p "genie/ws_$WSID" "dashboard/ws_$WSID"
for f in space_ids.json eval_run_A.json eval_run_A2.json eval_run_B.json eval_run_C.json; do
  [ -e "genie/$f" ] && [ ! -L "genie/$f" ] && { echo "✗ genie/$f is a regular file: move it to genie/ws_<id>/ first" >&2; exit 1; }
  ln -sfn "ws_$WSID/$f" "genie/$f"
done
[ -e dashboard/dashboard_id.txt ] && [ ! -L dashboard/dashboard_id.txt ] && { echo "✗ dashboard/dashboard_id.txt is a regular file" >&2; exit 1; }
ln -sfn "ws_$WSID/dashboard_id.txt" dashboard/dashboard_id.txt
echo "▶ State pointing to workspace $WSID (profile $PROFILE)"
