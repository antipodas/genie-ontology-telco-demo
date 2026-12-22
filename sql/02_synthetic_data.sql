-- =====================================================================
-- 02 · Viewo Telecom synthetic data
-- Data window: January 2024 -> October 2026 (fiscal year = calendar year)
-- Deterministic generation with hash() -> the same numbers always come out
-- The short seed strings inside hash() ('seg', 'tipo', 'baja', 'causa'...) come from the
-- original Spanish version. Do not translate them: changing a seed changes every number.
-- =====================================================================

-- ---------- Reference: provinces (with weight to spread customers) ----------
CREATE OR REPLACE TABLE ontology_demo.reference.dim_province AS
SELECT * FROM VALUES
  ('Madrid','Comunidad de Madrid',0,17),
  ('Barcelona','Cataluña',18,31),
  ('Valencia','Comunitat Valenciana',32,38),
  ('Sevilla','Andalucía',39,43),
  ('Málaga','Andalucía',44,47),
  ('Alicante','Comunitat Valenciana',48,51),
  ('Murcia','Región de Murcia',52,54),
  ('Bizkaia','País Vasco',55,57),
  ('A Coruña','Galicia',58,60),
  ('Zaragoza','Aragón',61,63),
  ('Asturias','Principado de Asturias',64,66),
  ('Las Palmas','Canarias',67,69),
  ('Santa Cruz de Tenerife','Canarias',70,71),
  ('Illes Balears','Illes Balears',72,74),
  ('Cádiz','Andalucía',75,77),
  ('Valladolid','Castilla y León',78,79),
  ('Granada','Andalucía',80,81),
  ('Pontevedra','Galicia',82,83),
  ('Navarra','Comunidad Foral de Navarra',84,85),
  ('Toledo','Castilla-La Mancha',86,87),
  ('Badajoz','Extremadura',88,89),
  ('Córdoba','Andalucía',90,91),
  ('Gipuzkoa','País Vasco',92,93),
  ('Cantabria','Cantabria',94,95),
  ('Salamanca','Castilla y León',96,97),
  ('León','Castilla y León',98,99)
AS t(province, region, weight_from, weight_to);

-- ---------- Customers ----------
CREATE OR REPLACE TABLE ontology_demo.customers.dim_customer AS
WITH base AS (
  SELECT id,
         (abs(hash(id,'seg')) % 10000) / 10000.0 AS r_seg,
         abs(hash(id,'prov')) % 100 AS r_prov,
         (abs(hash(id,'alta')) % 10000) / 10000.0 AS r_alta,
         abs(hash(id,'canal')) % 100 AS r_canal
  FROM range(1, 40001)
)
SELECT
  CASE WHEN b.id % 50 = 0 THEN concat('TST-', lpad(cast(b.id AS STRING), 6, '0'))
       ELSE concat('CUS-', lpad(cast(b.id AS STRING), 7, '0')) END AS customer_id,
  CASE WHEN b.id % 50 = 0 THEN 'Internal'
       WHEN b.r_seg < 0.72 THEN 'Residential'
       WHEN b.r_seg < 0.90 THEN 'Small business'
       ELSE 'Enterprise' END AS segment,
  p.province,
  p.region,
  date_add(DATE'2012-01-01', cast(b.r_alta * datediff(DATE'2026-09-30', DATE'2012-01-01') AS INT)) AS customer_since,
  CASE WHEN b.r_canal < 38 THEN 'Store'
       WHEN b.r_canal < 70 THEN 'Online'
       WHEN b.r_canal < 88 THEN 'Telesales'
       ELSE 'Dealer' END AS acquisition_channel
FROM base b
JOIN ontology_demo.reference.dim_province p ON b.r_prov BETWEEN p.weight_from AND p.weight_to;

-- ---------- Plans ----------
CREATE OR REPLACE TABLE ontology_demo.customers.dim_plan AS
SELECT * FROM VALUES
  ('T01','Mobile 10GB','Mobile postpaid',14.90, 12),
  ('T02','Mobile 50GB','Mobile postpaid',22.90, 12),
  ('T03','Mobile Unlimited','Mobile postpaid',32.90, 24),
  ('T04','Prepaid Top-up','Mobile prepaid',9.90, 0),
  ('T05','Fiber 600Mb','Fiber',34.90, 12),
  ('T06','Fiber 1Gb','Fiber',44.90, 12),
  ('T07','TV Essentials','TV',12.90, 0),
  ('T08','TV Total','TV',24.90, 12),
  ('T09','IoT Connect','M2M/IoT',1.90, 0),
  ('T10','IoT Fleet','M2M/IoT',4.50, 24),
  ('T11','Business Mobile Pro','Mobile postpaid',39.90, 24),
  ('T12','Business Fiber 1Gb','Fiber',69.90, 24)
AS t(plan_id, plan_name, line_type, monthly_fee_eur, commitment_months);

-- ---------- Lines (mobile, fiber, TV, IoT) ----------
-- seed_id = the original CLI- key. It is used ONLY as the hash seed, so the
-- synthetic numbers stay identical after the customer_id prefix change (CLI- -> CUS-).
CREATE OR REPLACE TABLE ontology_demo.customers.dim_line AS
WITH c AS (
  SELECT customer_id, segment, customer_since, seed_id,
         abs(hash(seed_id,'nl')) % 100 AS r_n,
         abs(hash(seed_id,'iot')) % 100 AS r_iot
  FROM (SELECT *, replace(customer_id, 'CUS-', 'CLI-') AS seed_id FROM ontology_demo.customers.dim_customer)
),
std AS (
  SELECT customer_id, segment, customer_since, seed_id, pos, 'STD' AS line_class
  FROM c LATERAL VIEW explode(sequence(1, CASE WHEN r_n < 40 THEN 1 WHEN r_n < 75 THEN 2 WHEN r_n < 92 THEN 3 ELSE 4 END)) e AS pos
),
iot AS (
  SELECT customer_id, segment, customer_since, seed_id, pos, 'IOT' AS line_class
  FROM c LATERAL VIEW explode(sequence(1, 2 + r_iot % 8)) e AS pos
  WHERE (segment = 'Enterprise' AND r_iot < 60) OR (segment = 'Small business' AND r_iot < 8)
),
all_lines AS (SELECT * FROM std UNION ALL SELECT * FROM iot),
r AS (
  SELECT *,
    row_number() OVER (ORDER BY seed_id, line_class, pos) AS rn,
    abs(hash(seed_id, pos, line_class, 'tipo')) % 100 AS r_type,
    abs(hash(seed_id, pos, line_class, 'tar')) % 100 AS r_plan,
    (abs(hash(seed_id, pos, line_class, 'act')) % 10000) / 10000.0 AS r_act,
    (abs(hash(seed_id, pos, line_class, 'baja')) % 10000) / 10000.0 AS r_baja,
    (abs(hash(seed_id, pos, line_class, 'fbaja')) % 10000) / 10000.0 AS r_fbaja,
    abs(hash(seed_id, pos, line_class, 'mot')) % 100 AS r_mot,
    abs(hash(seed_id, pos, line_class, 'dest')) % 100 AS r_dest
  FROM all_lines
),
typed AS (
  SELECT *,
    CASE
      WHEN line_class = 'IOT' THEN 'M2M/IoT'
      WHEN segment = 'Internal' THEN 'Mobile postpaid'
      WHEN segment = 'Residential' THEN CASE WHEN r_type < 38 THEN 'Mobile postpaid' WHEN r_type < 53 THEN 'Mobile prepaid' WHEN r_type < 81 THEN 'Fiber' ELSE 'TV' END
      ELSE CASE WHEN r_type < 55 THEN 'Mobile postpaid' WHEN r_type < 60 THEN 'Mobile prepaid' WHEN r_type < 90 THEN 'Fiber' ELSE 'TV' END
    END AS line_type,
    date_add(customer_since, cast(r_act * datediff(DATE'2026-10-31', customer_since) AS INT)) AS activation_date
  FROM r
),
with_plan AS (
  SELECT *,
    CASE
      WHEN line_type = 'M2M/IoT' THEN CASE WHEN r_plan < 70 THEN 'T09' ELSE 'T10' END
      WHEN line_type = 'Mobile prepaid' THEN 'T04'
      WHEN line_type = 'Mobile postpaid' AND segment = 'Enterprise' THEN CASE WHEN r_plan < 60 THEN 'T11' ELSE 'T03' END
      WHEN line_type = 'Mobile postpaid' THEN CASE WHEN r_plan < 35 THEN 'T01' WHEN r_plan < 75 THEN 'T02' ELSE 'T03' END
      WHEN line_type = 'Fiber' AND segment = 'Enterprise' THEN 'T12'
      WHEN line_type = 'Fiber' THEN CASE WHEN r_plan < 55 THEN 'T05' ELSE 'T06' END
      ELSE CASE WHEN r_plan < 50 THEN 'T07' ELSE 'T08' END
    END AS plan_id,
    CASE line_type WHEN 'Mobile prepaid' THEN 0.45 WHEN 'Mobile postpaid' THEN 0.30 WHEN 'Fiber' THEN 0.22 WHEN 'TV' THEN 0.30 ELSE 0.10 END
      * CASE WHEN segment = 'Internal' THEN 0.2 ELSE 1 END AS p_baja
  FROM typed
),
disconnections AS (
  SELECT *,
    date_add(DATE'2024-01-01', cast(r_fbaja * datediff(DATE'2026-10-31', DATE'2024-01-01') AS INT)) AS candidate_disconnection_date
  FROM with_plan
)
SELECT
  concat('LIN-', lpad(cast(rn AS STRING), 8, '0')) AS line_id,
  customer_id,
  line_type,
  plan_id,
  activation_date,
  CASE WHEN r_baja < p_baja AND candidate_disconnection_date >= date_add(activation_date, 31) THEN candidate_disconnection_date END AS disconnection_date,
  CASE WHEN r_baja < p_baja AND candidate_disconnection_date >= date_add(activation_date, 31) THEN
    CASE WHEN line_type = 'Mobile prepaid' THEN
           CASE WHEN r_mot < 35 THEN 'PORT_OUT' WHEN r_mot < 50 THEN 'VOLUNTARY_CANCELLATION' WHEN r_mot < 62 THEN 'NON_PAYMENT' ELSE 'PREPAID_TO_POSTPAID' END
         ELSE
           CASE WHEN r_mot < 45 THEN 'PORT_OUT' WHEN r_mot < 68 THEN 'VOLUNTARY_CANCELLATION' WHEN r_mot < 92 THEN 'NON_PAYMENT' ELSE 'OWNER_CHANGE' END
    END END AS disconnection_reason,
  CASE WHEN r_baja < p_baja AND candidate_disconnection_date >= date_add(activation_date, 31) AND line_type IN ('Mobile postpaid','Mobile prepaid','Fiber') AND r_mot < 45 THEN
    CASE WHEN r_dest < 34 THEN 'Orbital Mobile' WHEN r_dest < 61 THEN 'Vértice Telecom' WHEN r_dest < 83 THEN 'Pulsar' ELSE 'Low-cost MVNO' END END AS destination_operator
FROM disconnections;

ALTER TABLE ontology_demo.customers.dim_line ADD COLUMN line_status STRING;
UPDATE ontology_demo.customers.dim_line SET line_status = CASE WHEN disconnection_date IS NULL THEN 'ACTIVE' ELSE 'DISCONNECTED' END;

-- ---------- Monthly base (snapshot of each line each month) ----------
CREATE OR REPLACE TABLE ontology_demo.customers.fact_monthly_base AS
WITH l AS (
  SELECT l.*, c.segment
  FROM ontology_demo.customers.dim_line l JOIN ontology_demo.customers.dim_customer c USING (customer_id)
  WHERE trunc(l.activation_date, 'MM') <= DATE'2026-10-01'
    AND (l.disconnection_date IS NULL OR l.disconnection_date >= DATE'2024-01-01')
)
SELECT
  m AS month,
  line_id, customer_id, segment, line_type, plan_id,
  (activation_date < m) AS active_at_month_start,
  (trunc(activation_date, 'MM') = m) AS is_gross_add,
  (disconnection_date IS NOT NULL AND trunc(disconnection_date, 'MM') = m) AS is_disconnection,
  CASE WHEN disconnection_date IS NOT NULL AND trunc(disconnection_date, 'MM') = m THEN disconnection_reason END AS disconnection_reason,
  CASE WHEN disconnection_date IS NOT NULL AND trunc(disconnection_date, 'MM') = m THEN destination_operator END AS destination_operator
FROM l LATERAL VIEW explode(sequence(
    greatest(trunc(activation_date, 'MM'), DATE'2024-01-01'),
    least(trunc(coalesce(disconnection_date, DATE'2026-10-31'), 'MM'), DATE'2026-10-01'),
    INTERVAL 1 MONTH)) e AS m;

-- ---------- Monthly billing (amounts EXCLUDING VAT) ----------
CREATE OR REPLACE TABLE ontology_demo.finance.fact_monthly_billing AS
WITH p AS (
  SELECT p.month, p.line_id, p.customer_id, p.segment, p.line_type, p.plan_id, p.is_gross_add, p.is_disconnection, p.disconnection_reason,
         t.monthly_fee_eur, t.commitment_months, l.activation_date,
         CASE WHEN p.month >= DATE'2026-01-01' THEN 1.077 WHEN p.month >= DATE'2025-01-01' THEN 1.03 ELSE 1.0 END AS price_uplift,
         abs(hash(p.line_id, p.month, 'c1')) % 1000 AS r1,
         abs(hash(p.line_id, p.month, 'c2')) % 1000 AS r2,
         abs(hash(p.line_id, p.month, 'c3')) % 1000 AS r3
  FROM ontology_demo.customers.fact_monthly_base p
  JOIN ontology_demo.customers.dim_plan t USING (plan_id)
  JOIN ontology_demo.customers.dim_line l USING (line_id)
),
charges AS (
  SELECT month, line_id, customer_id, line_type, 'SERVICE_FEE' AS charge_type,
         CASE WHEN segment = 'Internal' THEN 0.0 ELSE round(monthly_fee_eur * price_uplift, 2) END AS amount_eur
  FROM p
  UNION ALL
  SELECT month, line_id, customer_id, line_type, 'ADDITIONAL_USAGE', round(2 + (r1 % 160) / 10.0, 2)
  FROM p WHERE line_type IN ('Mobile postpaid','Mobile prepaid') AND segment <> 'Internal' AND r1 < 250
  UNION ALL
  SELECT month, line_id, customer_id, line_type, 'ROAMING', round(5 + (r2 % 400) / 10.0, 2)
  FROM p WHERE line_type = 'Mobile postpaid' AND segment <> 'Internal'
            AND r2 < CASE WHEN month(p.month) IN (7, 8) THEN 150 WHEN month(p.month) IN (4, 12) THEN 60 ELSE 30 END
  UNION ALL
  SELECT month, line_id, customer_id, line_type, 'DEVICE_SALE', round(120 + (r3 * 7.3) % 980, 2)
  FROM p WHERE line_type = 'Mobile postpaid' AND segment <> 'Internal'
            AND r3 < CASE WHEN month(p.month) IN (11, 12) THEN 130 ELSE 65 END
  UNION ALL
  SELECT month, line_id, customer_id, line_type, 'ACTIVATION_FEE', 39.90
  FROM p WHERE is_gross_add AND line_type IN ('Fiber','TV') AND segment <> 'Internal' AND r1 >= 300
  UNION ALL
  SELECT month, line_id, customer_id, line_type, 'EARLY_TERMINATION_FEE', round(60 + (r2 % 90), 2)
  FROM p WHERE is_disconnection AND disconnection_reason IN ('PORT_OUT','VOLUNTARY_CANCELLATION')
            AND months_between(month, trunc(activation_date, 'MM')) < commitment_months AND r2 < 600
)
SELECT
  concat('INV-', date_format(month, 'yyyyMM'), '-', substr(line_id, 5), '-', charge_type) AS invoice_line_id,
  month, line_id, customer_id, line_type, charge_type, amount_eur,
  CAST(1.50 AS DECIMAL(5,2)) AS audiovisual_levy_pct
FROM charges;

-- ---------- Reporting calendar (fiscal year = calendar year, quarters 1Q25...) ----------
CREATE OR REPLACE TABLE ontology_demo.finance.dim_calendar AS
SELECT
  d AS date,
  trunc(d, 'MM') AS month,
  year(d) AS year,
  concat('Q', quarter(d)) AS quarter,
  concat(quarter(d), 'Q', substr(cast(year(d) AS STRING), 3, 2)) AS reporting_quarter,
  month(d) AS month_num
FROM (SELECT explode(sequence(DATE'2024-01-01', DATE'2026-12-31', INTERVAL 1 DAY)) AS d);

-- ---------- Regulatory levies (keeps only the CURRENT rate) ----------
CREATE OR REPLACE TABLE ontology_demo.finance.ref_regulatory_levies AS
SELECT * FROM VALUES
  ('AUDIOVISUAL', 'Audiovisual Fund contribution', CAST(1.50 AS DECIMAL(5,2)), 'Service revenue (excluding devices and VAT)', DATE'2026-01-01'),
  ('CNMC_GENERAL', 'CNMC general operator levy', CAST(0.10 AS DECIMAL(5,2)), 'Service revenue (excluding devices and VAT)', DATE'2025-01-01'),
  ('NUMBERING', 'Numbering reservation fee', CAST(0.03 AS DECIMAL(5,2)), 'Total revenue', DATE'2024-01-01')
AS t(levy_code, levy_name, current_rate_pct, calculation_base, last_updated);

-- ---------- NPS surveys ----------
CREATE OR REPLACE TABLE ontology_demo.customers.fact_nps_surveys AS
WITH s AS (
  SELECT id,
         abs(hash(id,'cli')) % 40000 + 1 AS cli_n,
         date_add(DATE'2024-01-01', cast(abs(hash(id,'f')) % datediff(DATE'2026-10-31', DATE'2024-01-01') AS INT)) AS survey_date,
         abs(hash(id,'canal')) % 100 AS r_canal,
         abs(hash(id,'score')) % 1000 AS r_score
  FROM range(1, 30001)
),
s2 AS (
  SELECT *,
    CASE WHEN r_canal < 35 THEN 'App' WHEN r_canal < 60 THEN 'Store' WHEN r_canal < 85 THEN 'Call center' ELSE 'Email' END AS survey_channel,
    -- the experience improves slightly over time and the call center scores worse
    r_score + CAST(datediff(survey_date, DATE'2024-01-01') / 8 AS INT) - CASE WHEN r_canal BETWEEN 60 AND 84 THEN 150 ELSE 0 END AS q
  FROM s
)
SELECT
  concat('SRV-', lpad(cast(id AS STRING), 6, '0')) AS survey_id,
  CASE WHEN cli_n % 50 = 0 THEN concat('TST-', lpad(cast(cli_n AS STRING), 6, '0')) ELSE concat('CUS-', lpad(cast(cli_n AS STRING), 7, '0')) END AS customer_id,
  survey_date,
  survey_channel,
  CASE WHEN q < 60 THEN 0 WHEN q < 110 THEN 2 WHEN q < 170 THEN 4 WHEN q < 250 THEN 5 WHEN q < 330 THEN 6
       WHEN q < 500 THEN 7 WHEN q < 690 THEN 8 WHEN q < 850 THEN 9 ELSE 10 END AS score
FROM s2;

-- ---------- Network: cells ----------
CREATE OR REPLACE TABLE ontology_demo.network.dim_cell AS
WITH b AS (
  SELECT id, abs(hash(id,'prov')) % 100 AS r_prov, abs(hash(id,'tec')) % 100 AS r_tec, abs(hash(id,'emp')) % 100 AS r_emp
  FROM range(1, 4001)
)
SELECT concat('CEL-', lpad(cast(b.id AS STRING), 5, '0')) AS cell_id,
       p.province, p.region,
       CASE WHEN b.r_tec < 55 THEN '4G' WHEN b.r_tec < 88 THEN '5G NSA' ELSE '5G SA' END AS technology,
       CASE WHEN b.r_emp < 68 THEN 'Urban' ELSE 'Rural' END AS site_type
FROM b JOIN ontology_demo.reference.dim_province p ON b.r_prov BETWEEN p.weight_from AND p.weight_to;

-- ---------- Network: incidents ----------
CREATE OR REPLACE TABLE ontology_demo.network.fact_network_incidents AS
WITH b AS (
  SELECT id,
         abs(hash(id,'cel')) % 4000 + 1 AS cel_n,
         abs(hash(id,'ini')) % (datediff(DATE'2026-10-31', DATE'2024-01-01') * 1440) AS min_ini,
         abs(hash(id,'tipo')) % 100 AS r_type,
         abs(hash(id,'prog')) % 100 AS r_prog,
         abs(hash(id,'dur')) % 1000 AS r_dur,
         abs(hash(id,'cli')) % 1000 AS r_cli,
         abs(hash(id,'causa')) % 100 AS r_causa
  FROM range(1, 20001)
),
c AS (
  SELECT *,
    CASE WHEN r_type < 42 THEN 'FULL_OUTAGE' ELSE 'DEGRADATION' END AS incident_type,
    (r_type < 42 AND r_prog < 38) AS is_planned_maintenance
  FROM b
)
SELECT
  concat('INC-', lpad(cast(id AS STRING), 6, '0')) AS incident_id,
  concat('CEL-', lpad(cast(cel_n AS STRING), 5, '0')) AS cell_id,
  CASE WHEN is_planned_maintenance
       THEN timestampadd(MINUTE, 60 + (r_dur % 180), CAST(date_add(DATE'2024-01-01', CAST(min_ini / 1440 AS INT)) AS TIMESTAMP))
       ELSE timestampadd(MINUTE, min_ini, TIMESTAMP'2024-01-01 00:00:00') END AS start_time,
  incident_type,
  is_planned_maintenance,
  CASE WHEN is_planned_maintenance THEN 120 + (r_dur % 240)
       WHEN incident_type = 'FULL_OUTAGE' THEN 5 + CAST(pow(r_dur / 1000.0, 3) * 600 AS INT)
       ELSE 10 + (r_dur % 300) END AS duration_min,
  CASE WHEN r_cli < 900 THEN 20 + r_cli ELSE 1000 + (r_cli - 900) * 60 END AS affected_customers,
  CASE WHEN is_planned_maintenance THEN 'Planned maintenance'
       WHEN r_causa < 30 THEN 'Power failure' WHEN r_causa < 55 THEN 'Fiber cut (transmission)'
       WHEN r_causa < 75 THEN 'Hardware failure' WHEN r_causa < 90 THEN 'Weather' ELSE 'Software / configuration' END AS cause
FROM c;

-- ---------- LEGACY: legacy extract from the old SAP BW (with VAT and a duplicated March 2025) ----------
CREATE OR REPLACE TABLE ontology_demo.legacy.sap_bw_billing AS
SELECT date_format(month, 'yyyyMM') AS period, line_id AS line_ref, customer_id AS cust_ref, charge_type AS charge_code,
       round(amount_eur * 1.21, 2) AS gross_amount, 'SAPBW' AS source_system
FROM ontology_demo.finance.fact_monthly_billing
WHERE month <= DATE'2025-12-01'
UNION ALL
SELECT date_format(month, 'yyyyMM'), line_id, customer_id, charge_type, round(amount_eur * 1.21, 2), 'SAPBW_RELOAD'
FROM ontology_demo.finance.fact_monthly_billing
WHERE month = DATE'2025-03-01';

-- ---------- Final row count ----------
SELECT 'dim_customer' t, count(*) n FROM ontology_demo.customers.dim_customer
UNION ALL SELECT 'dim_line', count(*) FROM ontology_demo.customers.dim_line
UNION ALL SELECT 'fact_monthly_base', count(*) FROM ontology_demo.customers.fact_monthly_base
UNION ALL SELECT 'fact_monthly_billing', count(*) FROM ontology_demo.finance.fact_monthly_billing
UNION ALL SELECT 'fact_nps_surveys', count(*) FROM ontology_demo.customers.fact_nps_surveys
UNION ALL SELECT 'fact_network_incidents', count(*) FROM ontology_demo.network.fact_network_incidents
UNION ALL SELECT 'sap_bw_billing', count(*) FROM ontology_demo.legacy.sap_bw_billing;
