-- Databricks notebook source
-- MAGIC %md
-- MAGIC # Genie Ontology Demo · Disponibilidad de red e incidencias críticas
-- MAGIC **Propietario:** Dirección de Operaciones de Red (NOC)

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 1. Disponibilidad de red (KPI de SLA)
-- MAGIC **Disponibilidad = 1 − (minutos de CORTE_TOTAL no programado) / (minutos-celda disponibles).**
-- MAGIC - Las **ventanas de mantenimiento programado** (`es_mantenimiento_programado = TRUE`) **no penalizan** la disponibilidad: están pactadas con el regulador y se hacen de madrugada.
-- MAGIC - Las **DEGRADACIONES** tampoco penalizan (el servicio sigue funcionando).
-- MAGIC - Objetivo de SLA: **≥ 99,98 %**. Referencia 2025: **99,9862 %**.
-- MAGIC - Tabla gold: `ontology_demo.red.agg_disponibilidad_diaria`; métrica certificada: `ontology_demo.red.mv_disponibilidad_red`.

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 2. Incidencia crítica
-- MAGIC Una incidencia es **crítica** si **NO es mantenimiento programado** y además:
-- MAGIC - afecta a **1.000 clientes o más** (`clientes_afectados >= 1000`), **o**
-- MAGIC - dura **más de 4 horas** (`duracion_min > 240`).
-- MAGIC
-- MAGIC Las incidencias críticas se escalan al Comité de Crisis y se reportan a la CNMC.

-- COMMAND ----------

SELECT year(fecha_hora_inicio) AS anio,
       count(*) AS incidencias,
       count_if(NOT es_mantenimiento_programado AND (clientes_afectados >= 1000 OR duracion_min > 240)) AS incidencias_criticas
FROM ontology_demo.red.fact_incidencias_red
GROUP BY 1
ORDER BY 1
