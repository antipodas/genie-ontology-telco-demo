#!/usr/bin/env bash
# Shows the result of the latest benchmark run of each Genie Agent (A, A2, B, C)
# Usage: scripts/show_benchmarks.sh <profile>
set -euo pipefail
PROFILE="${1:?profile}"
cd "$(dirname "$0")/.."
for k in A A2 B C; do
  sid=$(jq -r .$k genie/space_ids.json); rid=$(jq -r .eval_run_id genie/eval_run_$k.json)
  databricks genie genie-get-eval-run "$sid" "$rid" --profile "$PROFILE" -o json |
    jq -r --arg k "$k" '"Agent \($k): \(.eval_run_status) · correct \(.num_correct)/\(.num_questions) · to review \(.num_needs_review) · done \(.num_done)"'
done
