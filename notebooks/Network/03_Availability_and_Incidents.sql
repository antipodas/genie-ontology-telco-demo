-- Databricks notebook source
-- MAGIC %md
-- MAGIC # Unity Ontology Demo · Network availability and critical incidents
-- MAGIC **Owner:** Network Operations Directorate (NOC)

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 1. Network availability (SLA KPI)
-- MAGIC **Availability = 1 - (minutes of NON-planned FULL_OUTAGE) / (available cell-minutes).**
-- MAGIC - **Planned maintenance windows** (`is_planned_maintenance = TRUE`) **do not penalize** availability: they are agreed with the regulator and carried out overnight.
-- MAGIC - **DEGRADATIONS** do not penalize it either (the service keeps working).
-- MAGIC - SLA target: **≥ 99.98 %**. 2025 reference: **99.9862 %**.
-- MAGIC - Gold table: `ontology_demo.network.agg_daily_availability`; certified metric: `ontology_demo.network.mv_network_availability`.

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 2. Critical incident
-- MAGIC An incident is **critical** if it is **NOT planned maintenance** and also:
-- MAGIC - affects **1,000 customers or more** (`affected_customers >= 1000`), **or**
-- MAGIC - lasts **more than 4 hours** (`duration_min > 240`).
-- MAGIC
-- MAGIC Critical incidents are escalated to the Crisis Committee and reported to the CNMC.

-- COMMAND ----------

SELECT year(start_time) AS year,
       count(*) AS incidents,
       count_if(NOT is_planned_maintenance AND (affected_customers >= 1000 OR duration_min > 240)) AS critical_incidents
FROM ontology_demo.network.fact_network_incidents
GROUP BY 1
ORDER BY 1
