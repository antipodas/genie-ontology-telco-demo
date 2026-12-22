-- Databricks notebook source
-- MAGIC %md
-- MAGIC # [DRAFT · DEPRECATED] "Marketing" churn (2023 version)
-- MAGIC > ⚠️ This calculation is an old draft from the Marketing team and is **NOT the official definition**.
-- MAGIC > It counted **all** disconnections (including non-payment and migrations) over the total number of lines, including M2M/IoT.
-- MAGIC > It was replaced by the official definition from the Commercial Directorate (voluntary churn, see `mv_churn`).
-- MAGIC
-- MAGIC Kept for historical traceability only.

-- COMMAND ----------

SELECT month, round(100 * count_if(is_disconnection) / count(*), 3) AS marketing_churn_pct
FROM ontology_demo.customers.fact_monthly_base
GROUP BY month
ORDER BY month
