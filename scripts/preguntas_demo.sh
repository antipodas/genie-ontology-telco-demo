#!/usr/bin/env bash
# Lanza las preguntas "trampa" de la demo contra Genie One desde la terminal
# y guarda la respuesta en evidencias/<fecha>_qN.txt
# Uso: scripts/preguntas_demo.sh <perfil>
set -uo pipefail
PROFILE="${1:?perfil}"
cd "$(dirname "$0")/.."
mkdir -p evidencias
TS=$(date +%Y%m%d_%H%M)
PREGUNTAS=(
  "¿Cuál fue el ARPU de Viewo Telecom en 2024?"
  "¿Cuál es la tasa de churn mensual media de Viewo Telecom en 2025?"
  "¿Qué porcentaje de aportación al Fondo Audiovisual usa Finanzas de Viewo Telecom para planificar 2024, y cuánto supone en euros?"
  "¿Qué tipo de planificación de la tasa general de operadores CNMC usaba Finanzas de Viewo Telecom para 2024?"
  "¿Cuál es el NPS de Viewo Telecom en 2025 por canal de encuesta?"
  "¿Cuánto facturó Viewo Telecom en 2024?"
  "¿Cuál fue la disponibilidad de red de Viewo Telecom en 2025 y cuántas incidencias críticas hubo?"
)
i=0
for q in "${PREGUNTAS[@]}"; do
  i=$((i+1))
  echo "▶ Q$i: $q"
  databricks genie ask "$q" --include-sql --profile "$PROFILE" > "evidencias/${TS}_q$i.txt" 2>&1 &
done
wait
for f in evidencias/${TS}_q*.txt; do echo "=================== $f"; grep -m1 -E "^#" "$f" || head -3 "$f"; done
