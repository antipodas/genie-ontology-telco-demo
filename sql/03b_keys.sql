-- =====================================================================
-- 03b · Primary and foreign keys (informational) in Unity Catalog
-- Genie uses these relationships to know how the raw tables join,
-- instead of guessing from column names. They are informational:
-- Databricks does not enforce them, so only the ones that hold are declared
-- (checked: unique keys and no orphans in the synthetic data).
-- Run after 02 (the tables are recreated on every deployment).
-- =====================================================================

-- Primary keys (the column must be NOT NULL)
ALTER TABLE ontology_demo.reference.dim_province ALTER COLUMN province SET NOT NULL;
ALTER TABLE ontology_demo.reference.dim_province ADD CONSTRAINT pk_dim_province PRIMARY KEY (province);
ALTER TABLE ontology_demo.customers.dim_customer ALTER COLUMN customer_id SET NOT NULL;
ALTER TABLE ontology_demo.customers.dim_customer ADD CONSTRAINT pk_dim_customer PRIMARY KEY (customer_id);
ALTER TABLE ontology_demo.customers.dim_plan ALTER COLUMN plan_id SET NOT NULL;
ALTER TABLE ontology_demo.customers.dim_plan ADD CONSTRAINT pk_dim_plan PRIMARY KEY (plan_id);
ALTER TABLE ontology_demo.customers.dim_line ALTER COLUMN line_id SET NOT NULL;
ALTER TABLE ontology_demo.customers.dim_line ADD CONSTRAINT pk_dim_line PRIMARY KEY (line_id);
ALTER TABLE ontology_demo.customers.fact_monthly_base ALTER COLUMN line_id SET NOT NULL;
ALTER TABLE ontology_demo.customers.fact_monthly_base ALTER COLUMN month SET NOT NULL;
ALTER TABLE ontology_demo.customers.fact_monthly_base ADD CONSTRAINT pk_fact_monthly_base PRIMARY KEY (line_id, month);
ALTER TABLE ontology_demo.finance.fact_monthly_billing ALTER COLUMN invoice_line_id SET NOT NULL;
ALTER TABLE ontology_demo.finance.fact_monthly_billing ADD CONSTRAINT pk_fact_monthly_billing PRIMARY KEY (invoice_line_id);
ALTER TABLE ontology_demo.finance.dim_calendar ALTER COLUMN date SET NOT NULL;
ALTER TABLE ontology_demo.finance.dim_calendar ADD CONSTRAINT pk_dim_calendar PRIMARY KEY (date);
ALTER TABLE ontology_demo.finance.ref_regulatory_levies ALTER COLUMN levy_code SET NOT NULL;
ALTER TABLE ontology_demo.finance.ref_regulatory_levies ADD CONSTRAINT pk_ref_regulatory_levies PRIMARY KEY (levy_code);
ALTER TABLE ontology_demo.customers.fact_nps_surveys ALTER COLUMN survey_id SET NOT NULL;
ALTER TABLE ontology_demo.customers.fact_nps_surveys ADD CONSTRAINT pk_fact_nps_surveys PRIMARY KEY (survey_id);
ALTER TABLE ontology_demo.network.dim_cell ALTER COLUMN cell_id SET NOT NULL;
ALTER TABLE ontology_demo.network.dim_cell ADD CONSTRAINT pk_dim_cell PRIMARY KEY (cell_id);
ALTER TABLE ontology_demo.network.fact_network_incidents ALTER COLUMN incident_id SET NOT NULL;
ALTER TABLE ontology_demo.network.fact_network_incidents ADD CONSTRAINT pk_fact_network_incidents PRIMARY KEY (incident_id);

-- Foreign keys: how the tables relate
ALTER TABLE ontology_demo.customers.dim_customer ADD CONSTRAINT fk_customer_province FOREIGN KEY (province) REFERENCES ontology_demo.reference.dim_province;
ALTER TABLE ontology_demo.customers.dim_line ADD CONSTRAINT fk_line_customer FOREIGN KEY (customer_id) REFERENCES ontology_demo.customers.dim_customer;
ALTER TABLE ontology_demo.customers.dim_line ADD CONSTRAINT fk_line_plan FOREIGN KEY (plan_id) REFERENCES ontology_demo.customers.dim_plan;
ALTER TABLE ontology_demo.customers.fact_monthly_base ADD CONSTRAINT fk_base_line FOREIGN KEY (line_id) REFERENCES ontology_demo.customers.dim_line;
ALTER TABLE ontology_demo.customers.fact_monthly_base ADD CONSTRAINT fk_base_customer FOREIGN KEY (customer_id) REFERENCES ontology_demo.customers.dim_customer;
ALTER TABLE ontology_demo.customers.fact_monthly_base ADD CONSTRAINT fk_base_month FOREIGN KEY (month) REFERENCES ontology_demo.finance.dim_calendar;
ALTER TABLE ontology_demo.finance.fact_monthly_billing ADD CONSTRAINT fk_billing_line FOREIGN KEY (line_id) REFERENCES ontology_demo.customers.dim_line;
ALTER TABLE ontology_demo.finance.fact_monthly_billing ADD CONSTRAINT fk_billing_customer FOREIGN KEY (customer_id) REFERENCES ontology_demo.customers.dim_customer;
ALTER TABLE ontology_demo.finance.fact_monthly_billing ADD CONSTRAINT fk_billing_month FOREIGN KEY (month) REFERENCES ontology_demo.finance.dim_calendar;
ALTER TABLE ontology_demo.customers.fact_nps_surveys ADD CONSTRAINT fk_nps_customer FOREIGN KEY (customer_id) REFERENCES ontology_demo.customers.dim_customer;
ALTER TABLE ontology_demo.network.dim_cell ADD CONSTRAINT fk_cell_province FOREIGN KEY (province) REFERENCES ontology_demo.reference.dim_province;
ALTER TABLE ontology_demo.network.fact_network_incidents ADD CONSTRAINT fk_incident_cell FOREIGN KEY (cell_id) REFERENCES ontology_demo.network.dim_cell;

-- The "two tables call the same thing by different names" case: the legacy SAP BW extract uses
-- cust_ref / line_ref / gross_amount / period (yyyyMM) for what the current model calls
-- customer_id / line_id / amount_eur / month. The equivalence is documented in the column comments;
-- the table is deprecated, so the official source is still finance.fact_monthly_billing.
ALTER TABLE ontology_demo.legacy.sap_bw_billing ALTER COLUMN cust_ref COMMENT 'Equivalent to customers.dim_customer.customer_id (legacy SAP BW name).';
ALTER TABLE ontology_demo.legacy.sap_bw_billing ALTER COLUMN line_ref COMMENT 'Equivalent to customers.dim_line.line_id (legacy SAP BW name).';
ALTER TABLE ontology_demo.legacy.sap_bw_billing ALTER COLUMN gross_amount COMMENT 'Amount INCLUDING VAT. Not equivalent to finance.fact_monthly_billing.amount_eur, which excludes VAT.';
ALTER TABLE ontology_demo.legacy.sap_bw_billing ALTER COLUMN period COMMENT 'Month in yyyyMM format (text). Equivalent to finance.fact_monthly_billing.month (date, first day of the month).';
