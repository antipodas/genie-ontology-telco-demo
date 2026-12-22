-- =====================================================================
-- 03 · TECHNICAL comments (what any "regular" company would have)
-- Note: business rules (ARPU, churn, levies...) are NOT stored here.
-- They live in notebooks, queries and dashboards -> Unity Ontology learns them.
-- =====================================================================
COMMENT ON TABLE ontology_demo.customers.dim_customer IS 'Viewo Telecom customer master (one row per customer).';
ALTER TABLE ontology_demo.customers.dim_customer ALTER COLUMN customer_id COMMENT 'Customer identifier. Format CUS-NNNNNNN (real customers) or TST-NNNNNN.';
ALTER TABLE ontology_demo.customers.dim_customer ALTER COLUMN segment COMMENT 'Commercial segment: Residential, Small business, Enterprise, Internal.';
ALTER TABLE ontology_demo.customers.dim_customer ALTER COLUMN customer_since COMMENT 'Date on which the customer first signed up.';
ALTER TABLE ontology_demo.customers.dim_customer ALTER COLUMN acquisition_channel COMMENT 'Channel through which the customer was acquired.';

COMMENT ON TABLE ontology_demo.customers.dim_line IS 'Lines/services under contract (mobile postpaid, prepaid, fiber, TV, M2M/IoT). One row per line.';
ALTER TABLE ontology_demo.customers.dim_line ALTER COLUMN disconnection_reason COMMENT 'Reason for the line disconnection (null if still active).';
ALTER TABLE ontology_demo.customers.dim_line ALTER COLUMN destination_operator COMMENT 'Operator to which the line is ported in an outbound number portability.';

COMMENT ON TABLE ontology_demo.customers.dim_plan IS 'Plan catalog with monthly fee (excluding VAT) and commitment months.';

COMMENT ON TABLE ontology_demo.customers.fact_monthly_base IS 'Monthly snapshot of the base: one row per line and month in which the line existed.';
ALTER TABLE ontology_demo.customers.fact_monthly_base ALTER COLUMN month COMMENT 'First day of the snapshot month.';
ALTER TABLE ontology_demo.customers.fact_monthly_base ALTER COLUMN active_at_month_start COMMENT 'TRUE if the line was active on the 1st of the month.';
ALTER TABLE ontology_demo.customers.fact_monthly_base ALTER COLUMN is_disconnection COMMENT 'TRUE if the line was disconnected during the month.';
ALTER TABLE ontology_demo.customers.fact_monthly_base ALTER COLUMN is_gross_add COMMENT 'TRUE if the line was activated during the month.';

COMMENT ON TABLE ontology_demo.customers.fact_nps_surveys IS 'Responses to the recommendation survey (0-10) by channel.';

COMMENT ON TABLE ontology_demo.finance.fact_monthly_billing IS 'Monthly billing lines by line and charge type. Amounts in euros EXCLUDING VAT.';
ALTER TABLE ontology_demo.finance.fact_monthly_billing ALTER COLUMN charge_type COMMENT 'Billed charge type: SERVICE_FEE, ADDITIONAL_USAGE, ROAMING, DEVICE_SALE, ACTIVATION_FEE, EARLY_TERMINATION_FEE.';
ALTER TABLE ontology_demo.finance.fact_monthly_billing ALTER COLUMN amount_eur COMMENT 'Billed amount in euros, excluding VAT.';
ALTER TABLE ontology_demo.finance.fact_monthly_billing ALTER COLUMN audiovisual_levy_pct COMMENT 'Audiovisual levy percentage applied (value loaded by the ETL).';

COMMENT ON TABLE ontology_demo.finance.dim_calendar IS 'Daily reporting calendar of Viewo Telecom: year, quarter (Q1-Q4) and quarter in results format (1Q25).';
COMMENT ON TABLE ontology_demo.finance.ref_regulatory_levies IS 'Regulatory levies paid by Viewo Telecom. Contains the current rate of each levy.';

COMMENT ON TABLE ontology_demo.network.dim_cell IS 'Inventory of mobile network cells/sites.';
COMMENT ON TABLE ontology_demo.network.fact_network_incidents IS 'Network incidents by cell: full outages and degradations, planned or unplanned.';

COMMENT ON TABLE ontology_demo.legacy.sap_bw_billing IS 'Billing extract from the old SAP BW (period yyyyMM, gross_amount).';
