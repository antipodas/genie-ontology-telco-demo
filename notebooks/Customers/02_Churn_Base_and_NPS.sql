-- Databricks notebook source
-- MAGIC %md
-- MAGIC # Unity Ontology Demo · Base, churn and NPS (official definitions)
-- MAGIC **Owner:** Commercial Directorate · Customer Intelligence
-- MAGIC **Use:** monthly retention report for the Management Committee.  
-- MAGIC > Demo with **synthetic data**: the figures are not real Viewo Telecom data.

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 1. Base perimeter
-- MAGIC - The official base **excludes M2M/IoT lines** (they are reported in the IoT business) and **internal accounts** (`segment = 'Internal'`, `customer_id` TST-).
-- MAGIC - **Opening base** = lines with `active_at_month_start = TRUE` in `ontology_demo.customers.fact_monthly_base`.

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 2. Official churn = VOLUNTARY churn
-- MAGIC **Monthly churn rate = voluntary disconnections in the month / opening base.**
-- MAGIC
-- MAGIC | disconnection_reason | Counts as churn? |
-- MAGIC |---|---|
-- MAGIC | PORT_OUT | ✅ Yes |
-- MAGIC | VOLUNTARY_CANCELLATION | ✅ Yes |
-- MAGIC | NON_PAYMENT | ❌ No, it is *involuntary churn*, managed by Risk and reported separately |
-- MAGIC | PREPAID_TO_POSTPAID | ❌ No, the customer stays, only the product changes |
-- MAGIC | OWNER_CHANGE | ❌ No, the line remains with Viewo Telecom |
-- MAGIC
-- MAGIC - For a multi-month period, "average monthly churn" = voluntary disconnections in the period / sum of the opening bases of each month.
-- MAGIC - Reference: 2024 = **0.59 %**, 2025 = **0.65 %** monthly.
-- MAGIC - Certified metric: `ontology_demo.customers.mv_churn` → `MEASURE(\`Churn rate\`)`.

-- COMMAND ----------

SELECT c.year,
       round(100 * count(1) FILTER (WHERE p.is_disconnection AND p.disconnection_reason IN ('PORT_OUT','VOLUNTARY_CANCELLATION'))
                 / count(1) FILTER (WHERE p.active_at_month_start), 3) AS monthly_churn_pct
FROM ontology_demo.customers.fact_monthly_base p
JOIN ontology_demo.finance.dim_calendar c ON c.date = p.month
WHERE p.segment <> 'Internal' AND p.line_type <> 'M2M/IoT'
GROUP BY c.year
ORDER BY 1

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 3. NPS (Net Promoter Score)
-- MAGIC - **NPS = % promoters (9-10) - % detractors (0-6)**, scale -100 to +100.
-- MAGIC - **Not** the average score (the average sits around 7 and means nothing to the Committee).
-- MAGIC - Exclude surveys from internal accounts (TST-).
-- MAGIC - The **Call center** channel is the big detractor: very negative NPS (≈ -18) versus ≈ +12/+14 at Store and Email.

-- COMMAND ----------

SELECT survey_channel,
       round((count_if(score >= 9) - count_if(score <= 6)) * 100.0 / count(*), 1) AS nps
FROM ontology_demo.customers.fact_nps_surveys
WHERE customer_id NOT LIKE 'TST-%' AND year(survey_date) = 2025
GROUP BY survey_channel
ORDER BY nps DESC

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 4. Competition
-- MAGIC - Outbound portability is analysed by `destination_operator`. **Orbital Mobile** is the main taker of our lines.
