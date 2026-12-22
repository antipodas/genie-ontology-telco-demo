-- =====================================================================
-- 04 · MODELED KNOWLEDGE: Metric Views (certified KPIs)
-- A metric view = the SINGLE, governed definition of a KPI in Unity Catalog.
-- Unity Ontology treats them as the source of truth (more authority than what is learned).
-- =====================================================================

-- Auxiliary gold table: available minutes and outage minutes by day/province/technology
CREATE OR REPLACE TABLE ontology_demo.network.agg_daily_availability
COMMENT 'Gold: available minutes and outage minutes by day, province and technology. Base of the Network availability KPI.'
AS
WITH cells AS (
  SELECT province, region, technology, count(*) AS cell_count FROM ontology_demo.network.dim_cell GROUP BY ALL
),
days AS (SELECT explode(sequence(DATE'2024-01-01', DATE'2026-10-31', INTERVAL 1 DAY)) AS date),
outages AS (
  SELECT to_date(i.start_time) AS date, c.province, c.technology,
         sum(CASE WHEN i.incident_type = 'FULL_OUTAGE' AND NOT i.is_planned_maintenance THEN i.duration_min ELSE 0 END) AS unplanned_outage_minutes,
         sum(CASE WHEN i.incident_type = 'FULL_OUTAGE' AND i.is_planned_maintenance THEN i.duration_min ELSE 0 END) AS planned_outage_minutes
  FROM ontology_demo.network.fact_network_incidents i JOIN ontology_demo.network.dim_cell c USING (cell_id)
  GROUP BY ALL
)
SELECT d.date, ce.province, ce.region, ce.technology, ce.cell_count,
       ce.cell_count * 1440 AS available_minutes,
       coalesce(co.unplanned_outage_minutes, 0) AS unplanned_outage_minutes,
       coalesce(co.planned_outage_minutes, 0) AS planned_outage_minutes
FROM days d CROSS JOIN cells ce
LEFT JOIN outages co ON co.date = d.date AND co.province = ce.province AND co.technology = ce.technology;

-- ---------------------------------------------------------------------
-- Revenue and ARPU (Finance Directorate)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW ontology_demo.finance.mv_revenue
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
comment: "OFFICIAL revenue and ARPU KPIs of Viewo Telecom (Finance Directorate). Amounts excluding VAT. Always excludes internal/test accounts (segment Internal, customer_id TST-). Fiscal year = calendar year."
source: ontology_demo.finance.fact_monthly_billing
joins:
  - name: dim_cust
    source: ontology_demo.customers.dim_customer
    'on': source.customer_id = dim_cust.customer_id
  - name: dim_cal
    source: ontology_demo.finance.dim_calendar
    'on': source.month = dim_cal.date
filter: dim_cust.segment <> 'Internal'
dimensions:
  - name: Month
    expr: source.month
    comment: "Billing month (first day of the month)."
    synonyms: ["billing month", "period"]
  - name: Year
    expr: dim_cal.year
    comment: "Viewo Telecom fiscal year = calendar year (January-December)."
    synonyms: ["fiscal year", "FY", "calendar year", "financial year"]
  - name: Quarter
    expr: dim_cal.quarter
    comment: "Q1 = January-March, Q2 = April-June, Q3 = July-September, Q4 = October-December."
    synonyms: ["quarter", "Q", "calendar quarter"]
  - name: Reporting quarter
    expr: dim_cal.reporting_quarter
    comment: "Viewo Telecom results-reporting format: 1Q25 = January-March 2025, 2Q25 = April-June 2025."
    synonyms: ["1Q25", "2Q25", "3Q25", "4Q25", "quarterly period"]
  - name: Segment
    expr: dim_cust.segment
    synonyms: ["customer segment", "customer type"]
  - name: Line type
    expr: source.line_type
    synonyms: ["product", "service", "access technology"]
  - name: Charge type
    expr: source.charge_type
    synonyms: ["invoice charge", "charge"]
  - name: Province
    expr: dim_cust.province
  - name: Region
    expr: dim_cust.region
    synonyms: ["autonomous community", "CCAA", "region"]
measures:
  - name: Total revenue
    expr: SUM(source.amount_eur)
    comment: "Everything billed excluding VAT (includes device sales, activation fees and early termination fees)."
    synonyms: ["total billing", "gross billed revenue", "total sales"]
    format:
      type: currency
      currency_code: EUR
      decimal_places: {type: exact, places: 2}
  - name: Service revenue
    expr: SUM(source.amount_eur) FILTER (WHERE source.charge_type IN ('SERVICE_FEE', 'ADDITIONAL_USAGE', 'ROAMING'))
    comment: "Recurring service revenue: SERVICE_FEE + ADDITIONAL_USAGE + ROAMING. Excludes DEVICE_SALE, ACTIVATION_FEE and EARLY_TERMINATION_FEE. It is the base of the regulatory levies."
    synonyms: ["service revenue", "recurring revenue", "service income"]
    format:
      type: currency
      currency_code: EUR
      decimal_places: {type: exact, places: 2}
  - name: Device sales
    expr: SUM(source.amount_eur) FILTER (WHERE source.charge_type = 'DEVICE_SALE')
    synonyms: ["device revenue", "handset sales", "handset revenue"]
    format:
      type: currency
      currency_code: EUR
  - name: ARPU service revenue
    expr: SUM(source.amount_eur) FILTER (WHERE source.charge_type IN ('SERVICE_FEE', 'ADDITIONAL_USAGE', 'ROAMING') AND source.line_type <> 'M2M/IoT')
    comment: "ARPU numerator: service revenue excluding M2M/IoT lines."
  - name: ARPU line-months
    expr: COUNT(DISTINCT source.line_id || '|' || CAST(source.month AS STRING)) FILTER (WHERE source.line_type <> 'M2M/IoT')
    comment: "ARPU denominator: lines billed per month (excluding M2M/IoT)."
  - name: ARPU
    expr: MEASURE(`ARPU service revenue`) / MEASURE(`ARPU line-months`)
    comment: "OFFICIAL ARPU (Average Revenue Per User) in euros/line/month = service revenue (excluding devices, activations and penalties) / lines billed per month. Excludes M2M/IoT and internal accounts. For a year or quarter it is the monthly weighted average."
    synonyms: ["average revenue per line", "average revenue per user", "monthly ARPU", "ARPL"]
    format:
      type: currency
      currency_code: EUR
      decimal_places: {type: exact, places: 2}
$$;

-- ---------------------------------------------------------------------
-- Base and churn (Commercial Directorate)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW ontology_demo.customers.mv_churn
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
comment: "OFFICIAL KPIs for base, gross adds, disconnections and churn of Viewo Telecom (Commercial Directorate). Scope: excludes M2M/IoT lines and internal accounts (segment Internal)."
source: ontology_demo.customers.fact_monthly_base
joins:
  - name: dim_cal
    source: ontology_demo.finance.dim_calendar
    'on': source.month = dim_cal.date
filter: source.segment <> 'Internal' AND source.line_type <> 'M2M/IoT'
dimensions:
  - name: Month
    expr: source.month
  - name: Year
    expr: dim_cal.year
    comment: "Viewo Telecom fiscal year = calendar year (January-December)."
    synonyms: ["fiscal year", "FY", "calendar year", "financial year"]
  - name: Quarter
    expr: dim_cal.quarter
    comment: "Q1 = January-March, Q2 = April-June, Q3 = July-September, Q4 = October-December."
    synonyms: ["quarter", "Q", "calendar quarter"]
  - name: Reporting quarter
    expr: dim_cal.reporting_quarter
    comment: "Viewo Telecom results-reporting format: 1Q25 = January-March 2025, 2Q25 = April-June 2025."
    synonyms: ["1Q25", "2Q25", "3Q25", "4Q25", "quarterly period"]
  - name: Segment
    expr: source.segment
  - name: Line type
    expr: source.line_type
    synonyms: ["product", "service"]
  - name: Disconnection reason
    expr: source.disconnection_reason
  - name: Destination operator
    expr: source.destination_operator
    synonyms: ["competitor", "receiving operator"]
measures:
  - name: Opening base
    expr: COUNT(1) FILTER (WHERE source.active_at_month_start)
    comment: "Lines active on the 1st of the month. For a multi-month period it is the sum of the opening bases of each month."
    synonyms: ["base", "customer base", "active lines"]
  - name: Gross adds
    expr: COUNT(1) FILTER (WHERE source.is_gross_add)
    synonyms: ["activations", "acquisitions", "gross adds"]
  - name: Voluntary disconnections
    expr: COUNT(1) FILTER (WHERE source.is_disconnection AND source.disconnection_reason IN ('PORT_OUT', 'VOLUNTARY_CANCELLATION'))
    comment: "Disconnections that count as churn: PORT_OUT + VOLUNTARY_CANCELLATION."
  - name: Non-payment disconnections
    expr: COUNT(1) FILTER (WHERE source.is_disconnection AND source.disconnection_reason = 'NON_PAYMENT')
    comment: "Involuntary churn. Reported separately and NOT part of the official churn rate."
    synonyms: ["involuntary churn"]
  - name: Total disconnections
    expr: COUNT(1) FILTER (WHERE source.is_disconnection)
    comment: "All disconnections, including non-payment, prepaid-to-postpaid migrations and owner changes. NOT churn."
  - name: Churn rate
    expr: MEASURE(`Voluntary disconnections`) / MEASURE(`Opening base`)
    comment: "OFFICIAL monthly churn = voluntary disconnections (outbound portability + voluntary cancellation) / opening base. Excludes NON_PAYMENT, PREPAID_TO_POSTPAID and OWNER_CHANGE. For a multi-month period it is the weighted average monthly churn."
    synonyms: ["churn", "attrition rate", "churn rate", "monthly churn", "customer attrition"]
    format:
      type: percentage
      decimal_places: {type: exact, places: 2}
$$;

-- ---------------------------------------------------------------------
-- NPS (Customer experience)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW ontology_demo.customers.mv_nps
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
comment: "OFFICIAL Viewo Telecom NPS based on the recommendation surveys (0-10). Excludes internal accounts."
source: ontology_demo.customers.fact_nps_surveys
joins:
  - name: dim_cust
    source: ontology_demo.customers.dim_customer
    'on': source.customer_id = dim_cust.customer_id
  - name: dim_cal
    source: ontology_demo.finance.dim_calendar
    'on': source.survey_date = dim_cal.date
filter: dim_cust.segment <> 'Internal'
dimensions:
  - name: Survey date
    expr: source.survey_date
  - name: Month
    expr: dim_cal.month
  - name: Year
    expr: dim_cal.year
    comment: "Viewo Telecom fiscal year = calendar year (January-December)."
    synonyms: ["fiscal year", "FY", "calendar year", "financial year"]
  - name: Quarter
    expr: dim_cal.quarter
    comment: "Q1 = January-March, Q2 = April-June, Q3 = July-September, Q4 = October-December."
    synonyms: ["quarter", "Q", "calendar quarter"]
  - name: Reporting quarter
    expr: dim_cal.reporting_quarter
    comment: "Viewo Telecom results-reporting format: 1Q25 = January-March 2025, 2Q25 = April-June 2025."
    synonyms: ["1Q25", "2Q25", "3Q25", "4Q25", "quarterly period"]
  - name: Survey channel
    expr: source.survey_channel
    synonyms: ["channel", "touchpoint"]
  - name: Segment
    expr: dim_cust.segment
measures:
  - name: Surveys
    expr: COUNT(1)
    synonyms: ["responses", "number of surveys"]
  - name: Promoters
    expr: COUNT(1) FILTER (WHERE source.score >= 9)
  - name: Detractors
    expr: COUNT(1) FILTER (WHERE source.score <= 6)
  - name: NPS
    expr: (MEASURE(`Promoters`) - MEASURE(`Detractors`)) * 100.0 / MEASURE(`Surveys`)
    comment: "Net Promoter Score = % promoters (9-10) - % detractors (0-6). Scale from -100 to +100. It is NOT the average score."
    synonyms: ["net promoter score", "recommendation index"]
    format:
      type: number
      decimal_places: {type: exact, places: 1}
  - name: Average score
    expr: AVG(source.score)
    comment: "Simple average 0-10. Informational only: do NOT use it as NPS."
$$;

-- ---------------------------------------------------------------------
-- Network availability (Network Operations)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW ontology_demo.network.mv_network_availability
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
comment: "OFFICIAL network availability KPI of Viewo Telecom (Network Operations). Only non-planned full outages count as unavailability."
source: ontology_demo.network.agg_daily_availability
joins:
  - name: dim_cal
    source: ontology_demo.finance.dim_calendar
    'on': source.date = dim_cal.date
dimensions:
  - name: Date
    expr: source.date
  - name: Month
    expr: dim_cal.month
  - name: Year
    expr: dim_cal.year
    comment: "Viewo Telecom fiscal year = calendar year (January-December)."
    synonyms: ["fiscal year", "FY", "calendar year", "financial year"]
  - name: Quarter
    expr: dim_cal.quarter
    comment: "Q1 = January-March, Q2 = April-June, Q3 = July-September, Q4 = October-December."
    synonyms: ["quarter", "Q", "calendar quarter"]
  - name: Reporting quarter
    expr: dim_cal.reporting_quarter
    comment: "Viewo Telecom results-reporting format: 1Q25 = January-March 2025, 2Q25 = April-June 2025."
    synonyms: ["1Q25", "2Q25", "3Q25", "4Q25", "quarterly period"]
  - name: Province
    expr: source.province
  - name: Region
    expr: source.region
    synonyms: ["autonomous community", "CCAA", "region"]
  - name: Technology
    expr: source.technology
    synonyms: ["4G", "5G", "network generation"]
measures:
  - name: Unplanned outage minutes
    expr: SUM(source.unplanned_outage_minutes)
  - name: Planned maintenance minutes
    expr: SUM(source.planned_outage_minutes)
  - name: Network availability
    expr: 1 - SUM(source.unplanned_outage_minutes) / SUM(source.available_minutes)
    comment: "OFFICIAL availability = 1 - non-planned full outage minutes / available cell-minutes. Planned maintenance windows do NOT penalize."
    synonyms: ["availability", "uptime", "network SLA", "SLA"]
    format:
      type: percentage
      decimal_places: {type: exact, places: 4}
$$;
