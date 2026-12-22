-- =====================================================================
-- 01 · Catalog and schemas of the Viewo Telecom Unity Ontology demo (SYNTHETIC DATA)
-- One schema per business domain (best practice for Unity Ontology)
-- =====================================================================
CREATE CATALOG IF NOT EXISTS ontology_demo COMMENT 'Unity Ontology demo - Viewo Telecom. WARNING: 100% synthetic data generated for the demo, not real Viewo Telecom data.';

CREATE SCHEMA IF NOT EXISTS ontology_demo.reference COMMENT 'Shared reference data (geography) of Viewo Telecom. Owner: shared reference data (no single owner).';
CREATE SCHEMA IF NOT EXISTS ontology_demo.customers COMMENT 'Customers domain: customers, lines, plans, monthly base, disconnections (churn) and NPS surveys. Owner: Commercial Directorate.';
CREATE SCHEMA IF NOT EXISTS ontology_demo.finance COMMENT 'Finance domain: monthly billing, reporting calendar (fiscal year = calendar year, quarters Q1-Q4) and regulatory levies. Owner: Finance Directorate.';
CREATE SCHEMA IF NOT EXISTS ontology_demo.network COMMENT 'Network domain: cells/sites and network incidents. Owner: Network Operations Directorate.';
CREATE SCHEMA IF NOT EXISTS ontology_demo.legacy COMMENT 'DEPRECATED. Legacy extracts from the old SAP BW. Do not use for reporting: amounts include VAT and loads are duplicated. Owner: Finance Directorate.';

-- Re-apply the comments so that a schema created by an earlier run also gets them (CREATE ... IF NOT EXISTS does not update comments)
COMMENT ON SCHEMA ontology_demo.reference IS 'Shared reference data (geography) of Viewo Telecom. Owner: shared reference data (no single owner).';
COMMENT ON SCHEMA ontology_demo.customers IS 'Customers domain: customers, lines, plans, monthly base, disconnections (churn) and NPS surveys. Owner: Commercial Directorate.';
COMMENT ON SCHEMA ontology_demo.finance IS 'Finance domain: monthly billing, reporting calendar (fiscal year = calendar year, quarters Q1-Q4) and regulatory levies. Owner: Finance Directorate.';
COMMENT ON SCHEMA ontology_demo.network IS 'Network domain: cells/sites and network incidents. Owner: Network Operations Directorate.';
COMMENT ON SCHEMA ontology_demo.legacy IS 'DEPRECATED. Legacy extracts from the old SAP BW. Do not use for reporting: amounts include VAT and loads are duplicated. Owner: Finance Directorate.';
