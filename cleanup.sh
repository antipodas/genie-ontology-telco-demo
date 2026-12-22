#!/usr/bin/env bash
# =====================================================================
#  Deletes everything the demo created (IRREVERSIBLE). Finds objects by name, so it also works
#  from a fresh clone or after a deploy that failed half way.
#  Usage:
#    ./cleanup.sh <profile> --dry-run     # read only: what is still there and what bills while idle
#    ./cleanup.sh <profile> --stop-only   # stop the app, keep everything else
#    ./cleanup.sh <profile>               # delete everything (asks you to type DELETE)
#    ./cleanup.sh <profile> --yes         # same, without asking
#  NOTE: pages and domains belong to the ACCOUNT: if other workspaces in the same account use them,
#  they also disappear there. The SQL warehouse is not deleted (the demo reuses yours).
# =====================================================================
set -uo pipefail
PROFILE="${1:?Usage: ./cleanup.sh <profile> [--dry-run|--stop-only|--yes]}"; shift
cd "$(dirname "$0")"
python3 scripts/teardown.py --profile "$PROFILE" "$@"
rc=$?
# Forget the local state of this workspace once it is really empty
if [[ $rc -eq 0 && " $* " != *" --dry-run "* && " $* " != *" --stop-only "* ]]; then
  WSID=$(databricks metastores current --profile "$PROFILE" -o json 2>/dev/null | jq -r '.workspace_id // empty')
  [[ -n "$WSID" ]] && rm -rf "genie/ws_$WSID" "dashboard/ws_$WSID"
fi
exit $rc
