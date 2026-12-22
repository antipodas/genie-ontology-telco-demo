#!/usr/bin/env python3
"""
Crea (o actualiza) 4 Genie Agents (antes "Genie Spaces") para la demo:

  A)  "Unity Ontology Demo · A · Baseline"        -> tablas crudas, CERO contexto. Es "lo que haría cualquier agente".
  A2) "Unity Ontology Demo · A2 · Reglas en texto" -> mismas tablas crudas + las reglas de negocio escritas como instrucciones.
  B)  "Unity Ontology Demo · B · Finanzas y Clientes" -> curado: metric views certificadas, sinónimos, ejemplos.
  C)  "Unity Ontology Demo · C · Red"              -> curado para el dominio Red (un agente por dominio).

A, A2 y B comparten EXACTAMENTE los mismos benchmarks -> comparamos su % de acierto
(cuánto aporta cada capa: nada, reglas en texto, definición certificada).

Usa la API de Genie Agents (/api/2.0/genie/agents, con `definition` estructurado).
Las specs se escriben en el formato v2 de serialized_space y to_definition() las
convierte; la conversión está comprobada contra la que hace el propio servicio.
Con --legacy-api usa la API antigua (/api/2.0/genie/spaces + serialized_space).

Uso: python3 scripts/crear_genie_agents.py --profile <perfil> [--legacy-api]
Guarda los IDs en genie/space_ids.json y las definiciones en genie/agent_<X>.json
"""
import argparse
import json
import os
import uuid

from databricks.sdk import WorkspaceClient

PARENT = "/Workspace/Shared/Ontology Demo - Unity Ontology/Genie Agents"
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
    ("¿Cuál fue la disponibilidad de red en 2024?",
     "SELECT MEASURE(`Disponibilidad de red`) AS disponibilidad FROM ontology_demo.red.mv_disponibilidad_red WHERE `Año` = 2024"),
    ("¿Qué tecnología tuvo peor disponibilidad en 2025?",
     "SELECT `Tecnología`, MEASURE(`Disponibilidad de red`) AS disponibilidad FROM ontology_demo.red.mv_disponibilidad_red WHERE `Año` = 2025 GROUP BY ALL ORDER BY disponibilidad ASC LIMIT 1"),
    ("¿Qué provincia tuvo más incidencias críticas en 2025?",
     "SELECT c.provincia, count(*) AS criticas FROM ontology_demo.red.fact_incidencias_red i JOIN ontology_demo.red.dim_celda c USING (celda_id) WHERE year(i.fecha_hora_inicio) = 2025 AND NOT i.es_mantenimiento_programado AND (i.clientes_afectados >= 1000 OR i.duracion_min > 240) GROUP BY ALL ORDER BY criticas DESC LIMIT 1"),
    ("¿Cuál fue la causa más frecuente de las incidencias críticas en 2025?",
     "SELECT causa, count(*) AS criticas FROM ontology_demo.red.fact_incidencias_red WHERE year(fecha_hora_inicio) = 2025 AND NOT es_mantenimiento_programado AND (clientes_afectados >= 1000 OR duracion_min > 240) GROUP BY ALL ORDER BY criticas DESC LIMIT 1"),
    ("¿Cuántos minutos de corte no programado hubo en 2025?",
     "SELECT sum(duracion_min) AS minutos FROM ontology_demo.red.fact_incidencias_red WHERE year(fecha_hora_inicio) = 2025 AND tipo_incidencia = 'CORTE_TOTAL' AND NOT es_mantenimiento_programado"),
    ("¿Cuántas incidencias de mantenimiento programado hubo en 2025?",
     "SELECT count(*) AS programadas FROM ontology_demo.red.fact_incidencias_red WHERE year(fecha_hora_inicio) = 2025 AND es_mantenimiento_programado"),
    ("¿Cuántas celdas 5G tiene la red?",
     "SELECT count(*) AS celdas FROM ontology_demo.red.dim_celda WHERE tecnologia = '5G'"),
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
        "title": "Unity Ontology Demo · A · Baseline (solo tablas, sin contexto)",
        "description": "LÍNEA BASE de la demo: tablas crudas de Viewo Telecom SIN metric views, sin instrucciones, sin ejemplos ni sinónimos. Sirve para comparar con el agente curado.",
        "serialized": {
            "version": 2,
            "config": {"sample_questions": sample_questions(["¿Cuál fue el ARPU en 2024?", "¿Cuál fue el churn mensual en 2025?"], "A")},
            "data_sources": {"tables": [{"identifier": t} for t in sorted(tables)]},
            "benchmarks": benchmarks(BENCH_FYC, "A"),
        },
    }


# ---------------------------------------------------------------- A2) reglas en texto
# Mismas tablas crudas que A, pero con las reglas de negocio escritas como instrucciones
# (lo que la mayoría de equipos hace primero). Sin metric views ni SQL de ejemplo.
# Responde a "¿no basta con documentar las reglas?": mide cuánto aporta el texto
# frente a la definición certificada (B).
TEXT_A2 = """## REGLAS DE NEGOCIO DE VIEWO TELECOM (definiciones oficiales)
- Ejercicio = año natural. 1T25 = enero-marzo 2025, 2T25 = abril-junio 2025, etc.
- Cuentas internas: clientes con segmento 'Interno' (cliente_id empieza por TST-). Se excluyen de TODOS los KPIs.
- Ingresos de servicio = conceptos CUOTA_SERVICIO, CONSUMO_ADICIONAL y ROAMING. No incluyen VENTA_TERMINAL, CUOTA_ALTA ni PENALIZACION_PERMANENCIA. Importes sin IVA.
- Ingresos totales = todos los conceptos de fact_facturacion_mensual, sin IVA.
- ARPU = ingresos de servicio sin líneas M2M/IoT / número de líneas facturadas por mes (distintas linea_id por mes, sin M2M/IoT). Para un año, media ponderada mensual.
- Churn oficial mensual = bajas voluntarias (PORTABILIDAD_SALIENTE + BAJA_VOLUNTARIA) / líneas activas a inicio de mes, sin M2M/IoT ni cuentas internas. IMPAGO, MIGRACION_PREPAGO_POSTPAGO y CAMBIO_TITULAR no son churn.
- NPS = % promotores (9-10) menos % detractores (0-6), en escala -100 a 100. No es la media.
- Fondo Audiovisual planificado = ingresos de servicio x 0,90 % (2024), 1,20 % (2025), 1,50 % (2026). ref_tasas_regulatorias solo tiene el tipo vigente.
- La tabla legacy.facturacion_sap_bw está DEPRECADA (incluye IVA y un mes duplicado). No usarla.
- Responder en español."""


def space_reglas_texto():
    spec = space_baseline()
    spec["title"] = "Unity Ontology Demo · A2 · Reglas en texto (sin metric views)"
    spec["description"] = ("Mismas tablas crudas que A, con las reglas de negocio de Viewo Telecom escritas como instrucciones. "
                           "Sin metric views ni ejemplos. Mide cuánto aporta documentar en texto frente a certificar la definición.")
    ser = spec["serialized"]
    ser["config"]["sample_questions"] = sample_questions(["¿Cuál fue el ARPU en 2024?", "¿Cuál fue el churn mensual en 2025?"], "A2")
    ser["instructions"] = {"text_instructions": [{"id": hid("A2", "txt"), "content": [TEXT_A2]}]}
    ser["benchmarks"] = benchmarks(BENCH_FYC, "A2")
    return spec


# ---------------------------------------------------------------- B) curado
TEXT_FYC ="""## PURPOSE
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
        "title": "Unity Ontology Demo · B · Finanzas y Clientes (curado)",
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
        "title": "Unity Ontology Demo · C · Red (curado)",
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


# ---------------------------------------------------------------- formato nuevo (Genie Agents API)
JOIN_RT = "--rt=FROM_RELATIONSHIP_TYPE_"


def _one(v):
    """Las listas de una cadena del formato v2 pasan a ser una sola cadena."""
    return "\n".join(v) if isinstance(v, list) else v


def _cols(ccs):
    out = []
    for c in ccs:
        d = {"column": c["column_name"]}
        for k, v in c.items():
            if k != "column_name":
                d[k] = _one(v) if k == "description" else v
        out.append(d)
    return sorted(out, key=lambda x: x["column"])


def to_definition(ser: dict) -> dict:
    """serialized_space v2 -> definition de /api/2.0/genie/agents."""
    ds, ins = ser.get("data_sources", {}), ser.get("instructions", {})
    tables = []
    for t in ds.get("tables", []) + ds.get("metric_views", []):
        d = {"identifier": t["identifier"]}
        if t.get("description"):
            d["description"] = _one(t["description"])
        if t.get("column_configs"):
            d["column_configs"] = _cols(t["column_configs"])
        tables.append(d)
    resources = {"tables": sorted(tables, key=lambda x: x["identifier"])}
    if ins.get("sql_functions"):
        resources["sql_functions"] = sorted(ins["sql_functions"], key=lambda x: (x["id"], x["identifier"]))
    out_ins = {}
    if ins.get("text_instructions"):
        t = ins["text_instructions"][0]
        out_ins["text_instruction"] = {"id": t["id"], "content": _one(t["content"])}
    if ins.get("example_question_sqls"):
        out_ins["example_question_sqls"] = sorted([{k: _one(v) for k, v in e.items()} for e in ins["example_question_sqls"]], key=lambda x: x["id"])
    if ins.get("join_specs"):
        js = []
        for j in ins["join_specs"]:
            sql = [x for x in j["sql"] if not x.startswith(JOIN_RT)]
            rt = [x for x in j["sql"] if x.startswith(JOIN_RT)]
            d = {"id": j["id"], "left": j["left"], "right": j["right"], "sql": "\n".join(sql)}
            if rt:
                d["relationship_type"] = "GENIE_AGENT_JOIN_RELATIONSHIP_TYPE_" + rt[0][len(JOIN_RT):].rstrip("-")
            js.append(d)
        out_ins["join_specs"] = sorted(js, key=lambda x: x["id"])
    if ins.get("sql_snippets"):
        out_ins["sql_snippets"] = {k: sorted([{kk: (_one(vv) if kk == "sql" else vv) for kk, vv in x.items()} for x in v], key=lambda x: x["id"])
                                   for k, v in ins["sql_snippets"].items()}
    definition = {"config": {"sample_questions": [{"id": q["id"], "question": _one(q["question"])} for q in ser["config"]["sample_questions"]]},
                  "resources": resources}
    if out_ins:
        definition["instructions"] = out_ins
    if ser.get("benchmarks"):
        definition["benchmarks"] = {"questions": sorted([
            {"id": q["id"], "question": _one(q["question"]),
             "answer": [{"format": "GENIE_AGENT_BENCHMARK_ANSWER_FORMAT_" + a["format"], "content": _one(a["content"])} for a in q["answer"]]}
            for q in ser["benchmarks"]["questions"]], key=lambda x: x["id"], reverse=True)}
    return definition


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", required=True)
    ap.add_argument("--warehouse-id")
    ap.add_argument("--legacy-api", action="store_true", help="Usar /api/2.0/genie/spaces con serialized_space")
    a = ap.parse_args()
    w = WorkspaceClient(profile=a.profile)
    wh = a.warehouse_id or [x for x in w.warehouses.list()][0].id
    w.workspace.mkdirs(PARENT)
    os.makedirs("genie", exist_ok=True)
    ids_path = "genie/space_ids.json"
    ids = json.load(open(ids_path)) if os.path.exists(ids_path) else {}
    specs = (("A", space_baseline()), ("A2", space_reglas_texto()), ("B", space_fyc()), ("C", space_red()))
    for key, spec in specs:
        assert len(spec["title"]) <= 63, f"display_name de más de 63 caracteres: {spec['title']}"
        existed = key in ids
        if a.legacy_api:
            ser = json.dumps(spec["serialized"], ensure_ascii=False)
            body = {"title": spec["title"], "description": spec["description"], "warehouse_id": wh, "serialized_space": ser}
            if key in ids:
                w.api_client.do("PATCH", f"/api/2.0/genie/spaces/{ids[key]}", body=body)
            else:
                body["parent_path"] = PARENT
                ids[key] = w.api_client.do("POST", "/api/2.0/genie/spaces", body=body)["space_id"]
        else:
            definition = to_definition(spec["serialized"])
            json.dump(definition, open(f"genie/agent_{key}.json", "w"), ensure_ascii=False, indent=1)
            body = {"display_name": spec["title"], "description": spec["description"], "warehouse_id": wh, "definition": definition}
            if key in ids:
                w.api_client.do("PATCH", f"/api/2.0/genie/agents/{ids[key]}",
                                query={"update_mask": "display_name,description,warehouse_id,definition"}, body=body)
            else:
                body["parent_path"] = PARENT
                ids[key] = w.api_client.do("POST", "/api/2.0/genie/agents", body=body)["name"].split("/", 1)[1]
        print(f"{'actualizado' if existed else 'creado'} {key}: {spec['title']} ({ids[key]})")
        json.dump(ids, open(ids_path, "w"), indent=1)
    host = w.config.host.rstrip("/")
    for k, v in ids.items():
        print(f"  {k}: {host}/genie/rooms/{v}")


if __name__ == "__main__":
    main()
