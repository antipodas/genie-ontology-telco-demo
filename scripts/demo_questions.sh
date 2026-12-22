#!/usr/bin/env bash
# Launches the demo "trap" questions against Genie One from the terminal
# and saves each answer in evidence/<date>_qN.txt
# Usage: scripts/demo_questions.sh <profile>
set -uo pipefail
PROFILE="${1:?profile}"
cd "$(dirname "$0")/.."
mkdir -p evidence
TS=$(date +%Y%m%d_%H%M)
QUESTIONS=(
  "What was Viewo Telecom's ARPU in 2024?"
  "What was Viewo Telecom's average monthly churn rate in 2025?"
  "What Audiovisual Fund contribution rate does Viewo Telecom's Finance use to plan 2024, and how much is it in euros?"
  "What planning rate for the CNMC general operator levy did Viewo Telecom's Finance use for 2024?"
  "What was Viewo Telecom's NPS in 2025 by survey channel?"
  "How much did Viewo Telecom bill in 2024?"
  "What was Viewo Telecom's network availability in 2025 and how many critical incidents were there?"
)
i=0
for q in "${QUESTIONS[@]}"; do
  i=$((i+1))
  echo "▶ Q$i: $q"
  databricks genie ask "$q" --include-sql --profile "$PROFILE" > "evidence/${TS}_q$i.txt" 2>&1 &
done
wait
for f in evidence/${TS}_q*.txt; do echo "=================== $f"; grep -m1 -E "^#" "$f" || head -3 "$f"; done
