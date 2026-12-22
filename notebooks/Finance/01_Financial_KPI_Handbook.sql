-- Databricks notebook source
-- MAGIC %md
-- MAGIC # Unity Ontology Demo · Financial KPI handbook and planning assumptions
-- MAGIC **Owner:** Finance Directorate · Management Control
-- MAGIC **Status:** in force (reviewed at the close of fiscal year 2025)  
-- MAGIC > Demo with **synthetic data**: the figures are not real Viewo Telecom data.
-- MAGIC
-- MAGIC This notebook is the reference for how Finance calculates the KPIs reported to the Management Committee.
-- MAGIC If a number does not reconcile with this handbook, **the handbook wins**.

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 1. Fiscal year and reporting calendar
-- MAGIC - Viewo Telecom's fiscal year **is the calendar year** (1 January → 31 December).
-- MAGIC - Quarters in results-reporting format: **1Q25** = January-March 2025, **2Q25** = April-June 2025, etc.
-- MAGIC - January-September (9M) = cumulative of the first three quarters.
-- MAGIC - Always use `ontology_demo.finance.dim_calendar` (columns `year`, `quarter`, `reporting_quarter`).

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 2. Perimeter: internal and test accounts
-- MAGIC - Customers with `segment = 'Internal'` (their `customer_id` starts with **TST-**) are employee lines, lab lines and network test lines.
-- MAGIC - **Excluded from ALL KPIs** (revenue, ARPU, base, churn, NPS). They bill €0 and distort the ratios.

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 3. Service revenue vs total revenue
-- MAGIC | Charge type | Is it service revenue? |
-- MAGIC |---|---|
-- MAGIC | SERVICE_FEE | Yes |
-- MAGIC | ADDITIONAL_USAGE | Yes |
-- MAGIC | ROAMING | Yes |
-- MAGIC | DEVICE_SALE | **No** (device sales, very low margin) |
-- MAGIC | ACTIVATION_FEE | **No** (one-off) |
-- MAGIC | EARLY_TERMINATION_FEE | **No** (one-off) |
-- MAGIC
-- MAGIC All amounts in `fact_monthly_billing` are **excluding VAT**.

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 4. ARPU (Finance's official definition)
-- MAGIC **ARPU = service revenue / lines billed in the month** (euros per line per month).
-- MAGIC - M2M/IoT lines are excluded (they bill about €2 and drag the average down), and so are internal accounts.
-- MAGIC - For a multi-month period (e.g. a year or a quarter) it is a weighted average: service revenue of the period / line-months of the period.
-- MAGIC - Reference: ARPU 2024 = **€28.62**; 2025 = **€29.59**.

-- COMMAND ----------

SELECT c.year,
       round(sum(f.amount_eur) FILTER (WHERE f.charge_type IN ('SERVICE_FEE','ADDITIONAL_USAGE','ROAMING') AND f.line_type <> 'M2M/IoT')
           / count(DISTINCT f.line_id || '|' || cast(f.month AS STRING)) FILTER (WHERE f.line_type <> 'M2M/IoT'), 2) AS arpu_eur
FROM ontology_demo.finance.fact_monthly_billing f
JOIN ontology_demo.finance.dim_calendar c ON c.date = f.month
JOIN ontology_demo.customers.dim_customer cl ON cl.customer_id = f.customer_id
WHERE cl.segment <> 'Internal'
GROUP BY c.year
ORDER BY c.year

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 5. Regulatory levies: PLANNING rates by fiscal year
-- MAGIC ⚠️ **Important:** the table `ontology_demo.finance.ref_regulatory_levies` and the column `audiovisual_levy_pct` of `fact_monthly_billing`
-- MAGIC only contain the **rate in force today (fiscal year 2026)**. The ETL overwrites history, so they are **not valid for earlier years**.
-- MAGIC
-- MAGIC For planning, budgeting or recalculating earlier years, Finance uses these rates:
-- MAGIC
-- MAGIC ### Planning rates by year
-- MAGIC | Levy | 2024 | 2025 | 2026 |
-- MAGIC |---|---|---|---|
-- MAGIC | Audiovisual Fund contribution | **0.90 %** | **1.20 %** | **1.50 %** |
-- MAGIC | CNMC general operator levy | 0.08 % | 0.10 % | 0.10 % |
-- MAGIC
-- MAGIC - Calculation base of both: **service revenue** (excluding devices, activations, penalties and VAT).
-- MAGIC - Example: Audiovisual Fund contribution 2024 = 0.90 % × €14,219,646.50 = **€127,976.82**.

-- COMMAND ----------

SELECT c.year,
       round(sum(f.amount_eur), 2) AS service_revenue_eur,
       CASE c.year WHEN 2024 THEN 0.90 WHEN 2025 THEN 1.20 ELSE 1.50 END AS planning_audiovisual_pct,
       round(sum(f.amount_eur) * CASE c.year WHEN 2024 THEN 0.0090 WHEN 2025 THEN 0.0120 ELSE 0.0150 END, 2) AS audiovisual_fund_contribution_eur
FROM ontology_demo.finance.fact_monthly_billing f
JOIN ontology_demo.finance.dim_calendar c ON c.date = f.month
WHERE f.charge_type IN ('SERVICE_FEE','ADDITIONAL_USAGE','ROAMING')
GROUP BY c.year
ORDER BY c.year

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 6. Sources: which to use and which NOT to use
-- MAGIC - ✅ **Official source:** `ontology_demo.finance.fact_monthly_billing` (excluding VAT) and the certified metric view `ontology_demo.finance.mv_revenue`.
-- MAGIC - ❌ **Do NOT use** `ontology_demo.legacy.sap_bw_billing`: amounts **with VAT (21 %)** and March 2025 loaded **twice**. It is deprecated.
