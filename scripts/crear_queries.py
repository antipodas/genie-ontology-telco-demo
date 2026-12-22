#!/usr/bin/env python3
"""Crea queries SQL guardadas (fuente de 'conocimiento aprendido') y las ejecuta
para que aparezcan en el historial de queries.

Uso: python3 scripts/crear_queries.py --profile <perfil>
"""
import argparse
import json

from databricks.sdk import WorkspaceClient

PARENT = "/Workspace/Shared/Ontology Demo - Unity Ontology/Queries"

QUERIES = [
    ("Unity Ontology Demo · ARPU oficial por año (Finanzas)",
     "ARPU oficial de Finanzas: ingresos de servicio / líneas facturadas, sin M2M/IoT ni cuentas internas TST-.",
     """-- ARPU OFICIAL (Dirección Financiera)
-- Ingresos de servicio = CUOTA_SERVICIO + CONSUMO_ADICIONAL + ROAMING (sin terminales, altas ni penalizaciones)
-- Excluye líneas M2M/IoT y cuentas internas (segmento Interno / TST-)
SELECT `Año`, MEASURE(`ARPU`) AS arpu_eur
FROM ontology_demo.finanzas.mv_ingresos
GROUP BY ALL
ORDER BY 1"""),
    ("Unity Ontology Demo · Churn voluntario mensual (Comercial)",
     "Churn oficial = bajas voluntarias (portabilidad + baja voluntaria) / parque inicio de mes. Impago no es churn.",
     """-- CHURN OFICIAL (Dirección Comercial): solo PORTABILIDAD_SALIENTE y BAJA_VOLUNTARIA
-- IMPAGO = churn involuntario (aparte). MIGRACION_PREPAGO_POSTPAGO y CAMBIO_TITULAR no son churn.
SELECT `Mes`, MEASURE(`Tasa de churn`) AS churn, MEASURE(`Bajas voluntarias`) AS bajas_voluntarias, MEASURE(`Bajas por impago`) AS bajas_impago
FROM ontology_demo.clientes.mv_churn
GROUP BY ALL
ORDER BY 1"""),
    ("Unity Ontology Demo · Aportación Fondo Audiovisual por ejercicio (tipos de planificación)",
     "Tipos de planificación de Finanzas: 2024 0,90%, 2025 1,20%, 2026 1,50%. La tabla de tasas solo tiene el vigente.",
     """-- Tipos de PLANIFICACIÓN de la aportación al Fondo Audiovisual (Finanzas)
-- 2024 = 0,90 % | 2025 = 1,20 % | 2026 = 1,50 %
-- OJO: ref_tasas_regulatorias.porcentaje_vigente y fact_facturacion_mensual.tasa_audiovisual_pct solo tienen el valor vigente (1,50 %)
SELECT `Año`,
       MEASURE(`Ingresos de servicio`) AS base_ingresos_servicio,
       CASE `Año` WHEN 2024 THEN 0.90 WHEN 2025 THEN 1.20 ELSE 1.50 END AS tipo_planificacion_pct,
       MEASURE(`Ingresos de servicio`) * CASE `Año` WHEN 2024 THEN 0.0090 WHEN 2025 THEN 0.0120 ELSE 0.0150 END AS aportacion_eur
FROM ontology_demo.finanzas.mv_ingresos
GROUP BY ALL
ORDER BY 1"""),
    ("Unity Ontology Demo · NPS por canal (Experiencia de cliente)",
     "NPS = % promotores (9-10) - % detractores (0-6). No es la media.",
     """SELECT `Año`, `Canal de encuesta`, MEASURE(`NPS`) AS nps, MEASURE(`Encuestas`) AS encuestas
FROM ontology_demo.clientes.mv_nps
GROUP BY ALL
ORDER BY 1, 3 DESC"""),
    ("Unity Ontology Demo · Disponibilidad de red mensual (NOC)",
     "Disponibilidad = 1 - minutos de corte total NO programado / minutos-celda. Mantenimiento programado no penaliza.",
     """SELECT `Mes`, MEASURE(`Disponibilidad de red`) AS disponibilidad, MEASURE(`Minutos de corte no programado`) AS min_corte
FROM ontology_demo.red.mv_disponibilidad_red
GROUP BY ALL
ORDER BY 1"""),
    ("Unity Ontology Demo · Incidencias críticas por provincia (NOC)",
     "Incidencia crítica = no programada y (clientes_afectados >= 1000 o duración > 240 min).",
     """-- Incidencia CRÍTICA = NO mantenimiento programado Y (clientes_afectados >= 1000 O duracion_min > 240)
SELECT c.provincia, year(i.fecha_hora_inicio) AS anio,
       count_if(NOT i.es_mantenimiento_programado AND (i.clientes_afectados >= 1000 OR i.duracion_min > 240)) AS incidencias_criticas
FROM ontology_demo.red.fact_incidencias_red i
JOIN ontology_demo.red.dim_celda c USING (celda_id)
GROUP BY ALL
ORDER BY anio, incidencias_criticas DESC"""),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", required=True)
    ap.add_argument("--warehouse-id", default=None)
    a = ap.parse_args()
    w = WorkspaceClient(profile=a.profile)
    wh = a.warehouse_id or [x for x in w.warehouses.list()][0].id
    w.workspace.mkdirs(PARENT)
    existing = {q.display_name: q.id for q in w.queries.list()}
    for name, desc, sql in QUERIES:
        body = {"query": {"display_name": name, "description": desc, "query_text": sql,
                          "warehouse_id": wh, "parent_path": PARENT}}
        if name in existing:
            w.api_client.do("PATCH", f"/api/2.0/sql/queries/{existing[name]}",
                            body={"update_mask": "query_text,description,warehouse_id", "query": body["query"]})
            print("actualizada:", name)
        else:
            r = w.api_client.do("POST", "/api/2.0/sql/queries", body=body)
            print("creada:", name, r.get("id"))
        # ejecutarla (deja rastro en el historial de queries)
        w.statement_execution.execute_statement(statement=sql, warehouse_id=wh, wait_timeout="50s")


if __name__ == "__main__":
    main()
