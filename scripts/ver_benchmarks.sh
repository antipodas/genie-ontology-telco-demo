#!/usr/bin/env bash
# Muestra el resultado del último benchmark de cada Genie Agent (A, A2, B, C)
# Uso: scripts/ver_benchmarks.sh <perfil>
set -euo pipefail
PROFILE="${1:?perfil}"
cd "$(dirname "$0")/.."
for k in A A2 B C; do
  sid=$(jq -r .$k genie/space_ids.json); rid=$(jq -r .eval_run_id genie/eval_run_$k.json)
  databricks genie genie-get-eval-run "$sid" "$rid" --profile "$PROFILE" -o json |
    jq -r --arg k "$k" '"Agente \($k): \(.eval_run_status) · correctas \(.num_correct)/\(.num_questions) · a revisar \(.num_needs_review) · hechas \(.num_done)"'
done
