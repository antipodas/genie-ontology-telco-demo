#!/usr/bin/env python3
"""
Crea (o actualiza) 3 Genie Agents (antes "Genie Spaces") para la demo:

  A) "Genie Ontology Demo · A · Baseline (solo tablas)"   -> tablas crudas, CERO contexto. Es "lo que haría cualquier agente".
  B) "Genie Ontology Demo · B · Finanzas y Clientes"       -> curado: metric views certificadas, sinónimos, ejemplos, benchmarks.
  C) "Genie Ontology Demo · C · Red"                       -> curado para el dominio Red (un agente por dominio).

A y B comparten EXACTAMENTE los mismos benchmarks -> comparamos su % de acierto.

Uso: python3 scripts/crear_genie_agents.py --profile <perfil>
Guarda los IDs en genie/space_ids.json
"""
import argparse
import json
import os
import uuid

from databricks.sdk import WorkspaceClient

PARENT = "/Workspace/Shared/Ontology Demo - Genie Ontology/Genie Agents"
NS = uuid.UUID("6f1c6a1e-0000-4000-8000-0000000ab001")


def hid(*parts):
    return uuid.uuid5(NS, "|".join(parts)).hex


# ---------------------------------------------------------------- benchmarks
BENCH_FYC = [
    ("¿Cuál fue el ARPU de Viewo Telecom en 2024?",
     "SELECT MEASURE(`ARPU`) AS arpu FROM ontology_demo.finanzas.mv_ingresos WHERE `Año` = 2024"),
    ("Dame el ARPU del ejercicio 2025",
     "SELECT MEASURE(`ARPU`) AS arpu FROM ontology_demo.finanzas.mv_ingresos WHERE `Año` = 2025"),
    ("¿Cuál fue el ARPU de Fibra en 2025?",
     "SELECT MEASURE(`ARPU`) AS arpu FROM ontology_demo.finanzas.mv_ingresos WHERE `Año` = 2025 AND `Tipo de línea` = 'Fibra'"),
    ("ARPU por segmento de cliente en 2025",
     "SELECT `Segmento`, MEASURE(`ARPU`) AS arpu FROM ontology_demo.finanzas.mv_ingresos WHERE `Año` = 2025 GROUP BY ALL ORDER BY arpu DESC"),
    ("¿Cuál fue el ARPU del 1T25?",
     "SELECT MEASURE(`ARPU`) AS arpu FROM ontology_demo.finanzas.mv_ingresos WHERE `Trimestre reporting` = '1T25'"),
    ("¿Cuánto fueron los ingresos de servicio en 2025?",
     "SELECT MEASURE(`Ingresos de servicio`) AS ingresos_servicio FROM ontology_demo.finanzas.mv_ingresos WHERE `Año` = 2025"),
    ("¿Cuánto facturó Viewo Telecom en total, sin IVA, en 2024?",
     "SELECT MEASURE(`Ingresos totales`) AS ingresos_totales FROM ontology_demo.finanzas.mv_ingresos WHERE `Año` = 2024"),
    ("¿Qué aportación al Fondo Audiovisual planificó Finanzas para 2024?",
     "SELECT MEASURE(`Ingresos de servicio`) * 0.009 AS aportacion_eur FROM ontology_demo.finanzas.mv_ingresos WHERE `Año` = 2024"),
    ("¿Cuál fue la tasa de churn mensual media en 2025?",
     "SELECT MEASURE(`Tasa de churn`) AS churn FROM ontology_demo.clientes.mv_churn WHERE `Año` = 2025"),
    ("¿Cuál fue el churn mensual medio del ejercicio 2024?",
     "SELECT MEASURE(`Tasa de churn`) AS churn FROM ontology_demo.clientes.mv_churn WHERE `Año` = 2024"),
    ("¿Cuántas bajas que cuentan como churn hubo en 2024?",
     "SELECT MEASURE(`Bajas voluntarias`) AS bajas FROM ontology_demo.clientes.mv_churn WHERE `Año` = 2024"),
    ("¿Cuántas bajas por impago hubo en 2025?",
     "SELECT MEASURE(`Bajas por impago`) AS bajas_impago FROM ontology_demo.clientes.mv_churn WHERE `Año` = 2025"),
    ("¿A qué operador se portaron más líneas en 2025?",
     "SELECT `Operador destino`, MEASURE(`Bajas voluntarias`) AS lineas FROM ontology_demo.clientes.mv_churn WHERE `Año` = 2025 AND `Motivo de baja` = 'PORTABILIDAD_SALIENTE' AND `Operador destino` IS NOT NULL GROUP BY ALL ORDER BY lineas DESC LIMIT 1"),
    ("¿Cuál fue el NPS de Viewo Telecom en 2025?",
     "SELECT MEASURE(`NPS`) AS nps FROM ontology_demo.clientes.mv_nps WHERE `Año` = 2025"),
    ("¿Qué canal de encuesta tuvo el peor NPS en 2025?",
     "SELECT `Canal de encuesta`, MEASURE(`NPS`) AS nps FROM ontology_demo.clientes.mv_nps WHERE `Año` = 2025 GROUP BY ALL ORDER BY nps ASC LIMIT 1"),
]

BENCH_RED = [
    ("¿Cuál fue la disponibilidad de red en 2025?",
     "SELECT MEASURE(`Disponibilidad de red`) AS disponibilidad FROM ontology_demo.red.mv_disponibilidad_red WHERE `Año` = 2025"),
    ("¿Qué comunidad autónoma tuvo peor disponibilidad de red en 2025?",
     "SELECT `Comunidad autónoma`, MEASURE(`Disponibilidad de red`) AS disponibilidad FROM ontology_demo.red.mv_disponibilidad_red WHERE `Año` = 2025 GROUP BY ALL ORDER BY disponibilidad ASC LIMIT 1"),
    ("¿Cuántas incidencias críticas hubo en 2025?",
     "SELECT count(*) AS criticas FROM ontology_demo.red.fact_incidencias_red WHERE year(fecha_hora_inicio) = 2025 AND NOT es_mantenimiento_programado AND (clientes_afectados >= 1000 OR duracion_min > 240)"),
]


def benchmarks(items, prefix):
    qs = [{"id": hid(prefix, "bench", q), "question": [q], "answer": [{"format": "SQL", "content": [s]}]} for q, s in items]
    return {"questions": sorted(qs, key=lambda x: x["id"])}


def sample_questions(qs, prefix):
    return sorted([{"id": hid(prefix, "sq", q), "question": [q]} for q in qs], key=lambda x: x["id"])


def cc(name, desc=None, syn=None, match=False, exclude=False):
    d = {"column_name": name}
    if desc:
        d["description"] = [desc]
    if syn:
        d["synonyms"] = syn
    if match:
        d["enable_format_assistance"] = True
        d["enable_entity_matching"] = True
    if exclude:
        d["exclude"] = True
    return d


# ---------------------------------------------------------------- A) baseline
def space_baseline():
    tables = ["ontology_demo.clientes.dim_cliente", "ontology_demo.clientes.dim_linea", "ontology_demo.clientes.fact_encuestas_nps",
              "ontology_demo.clientes.fact_parque_mensual", "ontology_demo.finanzas.fact_facturacion_mensual",
              "ontology_demo.finanzas.ref_tasas_regulatorias", "ontology_demo.legacy.facturacion_sap_bw"]
    return {
        "title": "Genie Ontology Demo · A · Baseline (solo tablas, sin contexto)",
        "description": "LÍNEA BASE de la demo: tablas crudas de Viewo Telecom SIN metric views, sin instrucciones, sin ejemplos ni sinónimos. Sirve para comparar con el agente curado.",
        "serialized": {
            "version": 2,
            "config": {"sample_questions": sample_questions(["¿Cuál fue el ARPU en 2024?", "¿Cuál fue el churn mensual en 2025?"], "A")},
            "data_sources": {"tables": [{"identifier": t} for t in sorted(tables)]},
            "benchmarks": benchmarks(BENCH_FYC, "A"),
        },
    }


# ---------------------------------------------------------------- B) curado
TEXT_FYC = """## PURPOSE
- Responder preguntas de Dirección sobre ingresos, ARPU, churn y NPS de Viewo Telecom (operadora ficticia).
- Usuarios: Comité de Dirección, Finanzas y Comercial. Responder en español.

## DISAMBIGUATION
- "Año", "ejercicio" o "FY" = año natural (enero-diciembre). "1T25" = enero-marzo 2025 (dimensión Trimestre reporting).
- "Churn" sin más = churn voluntario oficial (medida Tasa de churn). Si piden "bajas totales" o "churn involuntario", usar esas medidas y aclarar que no son el churn oficial.
- "Ingresos" sin más en preguntas de ARPU o tasas = ingresos de servicio.

## DATA QUALITY NOTES
- ref_tasas_regulatorias.porcentaje_vigente solo contiene el tipo vigente (2026). Para ejercicios anteriores usar el snippet Tipo de planificación Fondo Audiovisual.

## CONSTRAINTS
- No mostrar identificadores individuales de cliente (cliente_id).

## Instructions you must follow when providing summaries
- Indicar siempre el año o periodo usado.
- ARPU en euros con 2 decimales; churn en porcentaje con 2 decimales; NPS con 1 decimal."""


def space_fyc():
    mvs = [
        {"identifier": "ontology_demo.clientes.mv_churn", "column_configs": sorted([
            cc("Motivo de baja", match=True), cc("Operador destino", match=True), cc("Segmento", match=True),
            cc("Tipo de línea", match=True), cc("Año", match=True)], key=lambda c: c["column_name"])},
        {"identifier": "ontology_demo.clientes.mv_nps", "column_configs": sorted([
            cc("Canal de encuesta", match=True), cc("Segmento", match=True), cc("Año", match=True)], key=lambda c: c["column_name"])},
        {"identifier": "ontology_demo.finanzas.mv_ingresos", "column_configs": sorted([
            cc("Concepto", match=True), cc("Segmento", match=True), cc("Tipo de línea", match=True),
            cc("Comunidad autónoma", match=True), cc("Provincia", match=True), cc("Año", match=True),
            cc("Trimestre reporting", match=True)], key=lambda c: c["column_name"])},
    ]
    tables = [{"identifier": "ontology_demo.finanzas.ref_tasas_regulatorias", "column_configs": sorted([
        cc("porcentaje_vigente", desc="Porcentaje VIGENTE hoy (2026). NO usar para ejercicios anteriores: ver tipos de planificación."),
        cc("codigo_tasa", match=True)], key=lambda c: c["column_name"])}]
    examples = [
        ("¿Cuál es el ARPU por tipo de línea en 2025?",
         "SELECT `Tipo de línea`, MEASURE(`ARPU`) AS arpu FROM ontology_demo.finanzas.mv_ingresos WHERE `Año` = 2025 GROUP BY ALL ORDER BY arpu DESC",
         "Patrón: medida certificada por dimensión y año."),
        ("Evolución mensual del churn voluntario",
         "SELECT `Mes`, MEASURE(`Tasa de churn`) AS churn, MEASURE(`Bajas voluntarias`) AS bajas_voluntarias FROM ontology_demo.clientes.mv_churn GROUP BY ALL ORDER BY `Mes`",
         "Patrón: serie temporal mensual."),
        ("¿Cuánto supone la aportación al Fondo Audiovisual por ejercicio según los tipos de planificación?",
         "SELECT `Año`, MEASURE(`Ingresos de servicio`) AS base, CASE `Año` WHEN 2024 THEN 0.009 WHEN 2025 THEN 0.012 ELSE 0.015 END AS tipo, MEASURE(`Ingresos de servicio`) * CASE `Año` WHEN 2024 THEN 0.009 WHEN 2025 THEN 0.012 ELSE 0.015 END AS aportacion_eur FROM ontology_demo.finanzas.mv_ingresos GROUP BY ALL ORDER BY `Año`",
         "Patrón: aplicar el tipo de planificación de cada ejercicio sobre los ingresos de servicio."),
        ("Top 3 operadores que más líneas nos captan por portabilidad",
         "SELECT `Operador destino`, MEASURE(`Bajas voluntarias`) AS lineas FROM ontology_demo.clientes.mv_churn WHERE `Motivo de baja` = 'PORTABILIDAD_SALIENTE' AND `Operador destino` IS NOT NULL GROUP BY ALL ORDER BY lineas DESC LIMIT 3",
         "Patrón: ranking."),
    ]
    snippets = {
        "expressions": [{"id": hid("B", "expr", "tipo_planif"), "alias": "tipo_planificacion_audiovisual",
                         "display_name": "Tipo de planificación Fondo Audiovisual",
                         "sql": ["CASE mv_ingresos.`Año` WHEN 2024 THEN 0.009 WHEN 2025 THEN 0.012 ELSE 0.015 END"],
                         "synonyms": ["tasa audiovisual planificada", "planning rate", "tipo de planificación"]}],
    }
    return {
        "title": "Genie Ontology Demo · B · Finanzas y Clientes (curado)",
        "description": "Agente CURADO de Viewo Telecom para Dirección: ingresos, ARPU, tasas regulatorias, parque, churn y NPS. Usa SOLO metric views certificadas (finanzas.mv_ingresos, clientes.mv_churn, clientes.mv_nps). Ejercicio = año natural.",
        "serialized": {
            "version": 2,
            "config": {"sample_questions": sample_questions([
                "¿Cuál fue el ARPU de 2025 por tipo de línea?",
                "¿Cómo ha evolucionado el churn voluntario mes a mes?",
                "¿Qué aportación al Fondo Audiovisual planificó Finanzas para cada ejercicio?",
                "¿Qué canal tiene peor NPS y cómo ha evolucionado?"], "B")},
            "data_sources": {"metric_views": sorted(mvs, key=lambda x: x["identifier"]), "tables": tables},
            "instructions": {
                "text_instructions": [{"id": hid("B", "txt"), "content": [TEXT_FYC]}],
                "example_question_sqls": sorted([{"id": hid("B", "ex", q), "question": [q], "sql": [s], "usage_guidance": [g]} for q, s, g in examples], key=lambda x: x["id"]),
                "sql_snippets": snippets,
            },
            "benchmarks": benchmarks(BENCH_FYC, "B"),
        },
    }


# ---------------------------------------------------------------- C) red
def space_red():
    return {
        "title": "Genie Ontology Demo · C · Red (curado)",
        "description": "Agente CURADO del dominio Red de Viewo Telecom: disponibilidad de red (KPI certificado) e incidencias por celda, provincia y tecnología.",
        "serialized": {
            "version": 2,
            "config": {"sample_questions": sample_questions([
                "¿Cuál fue la disponibilidad de red por comunidad autónoma en 2025?",
                "¿Cuántas incidencias críticas hubo por provincia en 2025?",
                "¿Cuáles son las principales causas de los cortes no programados?",
                "¿Qué clientes Gran Empresa se vieron afectados por la incidencia INC-003662?"], "C")},
            "data_sources": {
                "metric_views": [{"identifier": "ontology_demo.red.mv_disponibilidad_red", "column_configs": sorted([
                    cc("Comunidad autónoma", match=True), cc("Provincia", match=True), cc("Tecnología", match=True)], key=lambda c: c["column_name"])}],
                "tables": [
                    # knowledge graph de instancias (sql/05): impacto de negocio de las incidencias críticas
                    {"identifier": "ontology_demo.grafo.v_impacto_incidencias_criticas", "column_configs": sorted([
                        cc("provincia", match=True), cc("causa", match=True)], key=lambda c: c["column_name"])},
                    {"identifier": "ontology_demo.red.dim_celda", "column_configs": sorted([
                        cc("provincia", match=True), cc("tecnologia", match=True), cc("tipo_emplazamiento", match=True)], key=lambda c: c["column_name"])},
                    {"identifier": "ontology_demo.red.fact_incidencias_red", "column_configs": sorted([
                        cc("causa", match=True), cc("tipo_incidencia", match=True),
                        cc("es_mantenimiento_programado", desc="TRUE = ventana de mantenimiento pactada. No penaliza la disponibilidad ni cuenta como incidencia crítica.")], key=lambda c: c["column_name"])},
                ]},
            "instructions": {
                "join_specs": [{"id": hid("C", "join"), "left": {"identifier": "ontology_demo.red.fact_incidencias_red", "alias": "fact_incidencias_red"},
                                "right": {"identifier": "ontology_demo.red.dim_celda", "alias": "dim_celda"},
                                "sql": ["`fact_incidencias_red`.`celda_id` = `dim_celda`.`celda_id`", "--rt=FROM_RELATIONSHIP_TYPE_MANY_TO_ONE--"]}],
                "sql_snippets": {"filters": [{"id": hid("C", "filter", "critica"), "display_name": "Incidencia crítica",
                                              "sql": ["NOT fact_incidencias_red.es_mantenimiento_programado AND (fact_incidencias_red.clientes_afectados >= 1000 OR fact_incidencias_red.duracion_min > 240)"],
                                              "synonyms": ["incidencias críticas", "incidentes graves", "crisis"]}]},
                # recorrido del knowledge graph como herramienta: Incidencia -> Celda <- Línea <- Cliente
                "sql_functions": [{"id": hid("C", "fn", "impacto"), "identifier": "ontology_demo.grafo.impacto_incidencia"}],
                "text_instructions": [{"id": hid("C", "txt"), "content": [
                    "## IMPACTO DE NEGOCIO DE UNA INCIDENCIA (knowledge graph)\n"
                    "- Para saber A QUIÉN afecta una incidencia usa la función ontology_demo.grafo.impacto_incidencia(incidencia_id): recorre Incidencia -> Celda <- Línea <- Cliente.\n"
                    "- Si preguntan por un segmento (p. ej. Gran Empresa), filtra por segmento en SQL y calcula los totales (count, sum) en SQL; no los cuentes a mano en el texto.\n"
                    "- 'clientes_afectados' de la incidencia es la estimación de la red; los clientes identificados por el grafo son los titulares de líneas servidas por la celda.\n"
                    "- Responder en español."]}],
                "example_question_sqls": sorted([{"id": hid("C", "ex", q), "question": [q], "sql": [sq], "usage_guidance": [g]} for q, sq, g in [
                    ("¿Qué clientes Gran Empresa se vieron afectados por la incidencia INC-003662 y cuántos ingresos suponen?",
                     "SELECT cliente_id, lineas_afectadas, ingresos_servicio_mes_eur, count(*) OVER () AS total_clientes_gran_empresa, sum(ingresos_servicio_mes_eur) OVER () AS total_ingresos_gran_empresa_mes_eur FROM ontology_demo.grafo.impacto_incidencia('INC-003662') WHERE segmento = 'Gran Empresa' ORDER BY ingresos_servicio_mes_eur DESC",
                     "Patrón: impacto de una incidencia en un segmento, con totales calculados en SQL."),
                    ("¿Qué incidencias críticas de 2025 afectaron a más clientes Gran Empresa?",
                     "SELECT incidencia_id, provincia, tecnologia, fecha_hora_inicio, clientes_gran_empresa, ingresos_gran_empresa_mes_eur FROM ontology_demo.grafo.v_impacto_incidencias_criticas WHERE year(fecha_hora_inicio) = 2025 ORDER BY clientes_gran_empresa DESC, ingresos_gran_empresa_mes_eur DESC LIMIT 10",
                     "Patrón: ranking de incidencias críticas por impacto en el grafo."),
                ]], key=lambda x: x["id"]),
            },
            "benchmarks": benchmarks(BENCH_RED, "C"),
        },
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", required=True)
    ap.add_argument("--warehouse-id")
    a = ap.parse_args()
    w = WorkspaceClient(profile=a.profile)
    wh = a.warehouse_id or [x for x in w.warehouses.list()][0].id
    w.workspace.mkdirs(PARENT)
    os.makedirs("genie", exist_ok=True)
    ids_path = "genie/space_ids.json"
    ids = json.load(open(ids_path)) if os.path.exists(ids_path) else {}
    for key, spec in (("A", space_baseline()), ("B", space_fyc()), ("C", space_red())):
        ser = json.dumps(spec["serialized"], ensure_ascii=False)
        json.dump(spec["serialized"], open(f"genie/space_{key}.json", "w"), ensure_ascii=False, indent=1)
        body = {"title": spec["title"], "description": spec["description"], "warehouse_id": wh, "serialized_space": ser}
        if key in ids:
            w.api_client.do("PATCH", f"/api/2.0/genie/spaces/{ids[key]}", body=body)
            print(f"actualizado {key}: {spec['title']} ({ids[key]})")
        else:
            body["parent_path"] = PARENT
            r = w.api_client.do("POST", "/api/2.0/genie/spaces", body=body)
            ids[key] = r["space_id"]
            print(f"creado {key}: {spec['title']} ({ids[key]})")
        json.dump(ids, open(ids_path, "w"), indent=1)
    host = w.config.host.rstrip("/")
    for k, v in ids.items():
        print(f"  {k}: {host}/genie/rooms/{v}")


if __name__ == "__main__":
    main()
