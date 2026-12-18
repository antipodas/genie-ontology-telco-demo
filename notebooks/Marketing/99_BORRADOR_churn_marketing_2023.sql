-- Databricks notebook source
-- MAGIC %md
-- MAGIC # [BORRADOR · OBSOLETO] Churn "marketing" (versión 2023)
-- MAGIC > ⚠️ Este cálculo es un borrador antiguo del equipo de Marketing y **NO es la definición oficial**.
-- MAGIC > Contaba **todas** las bajas (incluidas impago y migraciones) sobre el total de líneas, incluidas M2M/IoT.
-- MAGIC > Se sustituyó por la definición oficial de la Dirección Comercial (churn voluntario, ver `mv_churn`).
-- MAGIC
-- MAGIC Se mantiene solo por trazabilidad histórica.

-- COMMAND ----------

SELECT mes, round(100 * count_if(es_baja_mes) / count(*), 3) AS churn_marketing_pct
FROM ontology_demo.clientes.fact_parque_mensual
GROUP BY mes
ORDER BY mes
