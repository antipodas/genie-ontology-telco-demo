-- =====================================================================
-- 05 · INSTANCE KNOWLEDGE GRAPH (complement to Unity Ontology)
--
-- Unity Ontology = the MEANING (what "churn" is, what a "critical incident" is,
--                  which source wins). Governed context for the AI.
-- Knowledge graph = the INSTANCES and their relationships (THIS customer, THIS line,
--                  THIS cell, THIS incident). Multi-hop traversals.
--
-- Property graph format (nodes + edges) in Delta tables governed by Unity Catalog:
-- query it with SQL, or load it as-is into Neo4j (Neo4j Spark Connector or
-- neo4j-admin import) if you want to use Cypher.
-- 100% SYNTHETIC DATA.
-- =====================================================================

CREATE SCHEMA IF NOT EXISTS ontology_demo.graph
COMMENT 'Instance knowledge graph (property graph: nodes + edges) built from the Customers and Network tables. Complements Unity Ontology: the Ontology provides the meaning and business rules, the graph provides the relationships between instances for multi-hop traversals. Exportable to Neo4j. Synthetic data. Owner: Network Operations Directorate.';

COMMENT ON SCHEMA ontology_demo.graph IS 'Instance knowledge graph (property graph: nodes + edges) built from the Customers and Network tables. Complements Unity Ontology: the Ontology provides the meaning and business rules, the graph provides the relationships between instances for multi-hop traversals. Exportable to Neo4j. Synthetic data. Owner: Network Operations Directorate.';

-- ---------------------------------------------------------------------
-- Relationship missing from the relational model: which cell serves each
-- mobile / IoT line. Synthetic and deterministic: a cell in the customer's
-- province, chosen by a hash of the line.
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE ontology_demo.graph.line_cell_service
COMMENT 'Main serving cell of each active mobile or M2M/IoT line (synthetic, deterministic assignment within the customer province).'
AS
WITH cells AS (
  SELECT cell_id, province,
         row_number() OVER (PARTITION BY province ORDER BY cell_id) - 1 AS rn,
         count(*) OVER (PARTITION BY province) AS n
  FROM ontology_demo.network.dim_cell
),
lines AS (
  SELECT l.line_id, c.province, pmod(hash(l.line_id, 'celda'), 1000003) AS h
  FROM ontology_demo.customers.dim_line l
  JOIN ontology_demo.customers.dim_customer c USING (customer_id)
  WHERE l.line_type IN ('Mobile postpaid', 'Mobile prepaid', 'M2M/IoT')
    AND c.segment <> 'Internal'
)
SELECT l.line_id, ce.cell_id
FROM lines l
JOIN cells ce ON ce.province = l.province AND ce.rn = pmod(l.h, ce.n);

-- ---------------------------------------------------------------------
-- NODES
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE ontology_demo.graph.nodes (
  node_id STRING NOT NULL COMMENT 'Unique node identifier (prefix per type: cus:, lin:, plan:, cel:, prov:, inc:).',
  type STRING NOT NULL COMMENT 'Node label (label in Neo4j): Customer, Line, Plan, Cell, Province, Incident.',
  label STRING COMMENT 'Readable name of the node.',
  properties MAP<STRING, STRING> COMMENT 'Node properties (property graph).'
)
COMMENT 'Nodes of the instance knowledge graph (property graph). One node per customer, line, plan, cell, province and network incident.'
CLUSTER BY (type);

INSERT OVERWRITE ontology_demo.graph.nodes
SELECT concat('cus:', customer_id), 'Customer', customer_id,
       map('segment', segment, 'province', province, 'acquisition_channel', acquisition_channel)
FROM ontology_demo.customers.dim_customer WHERE segment <> 'Internal'
UNION ALL
SELECT concat('lin:', line_id), 'Line', line_id,
       map('line_type', line_type, 'status', line_status)
FROM ontology_demo.customers.dim_line WHERE NOT startswith(customer_id, 'TST-')
UNION ALL
SELECT concat('plan:', plan_id), 'Plan', plan_name,
       map('line_type', line_type, 'monthly_fee_eur', CAST(monthly_fee_eur AS STRING))
FROM ontology_demo.customers.dim_plan
UNION ALL
SELECT concat('cel:', cell_id), 'Cell', cell_id,
       map('technology', technology, 'site_type', site_type, 'province', province)
FROM ontology_demo.network.dim_cell
UNION ALL
SELECT concat('prov:', province), 'Province', province, map('region', region)
FROM ontology_demo.reference.dim_province
UNION ALL
SELECT concat('inc:', incident_id), 'Incident', incident_id,
       map('incident_type', incident_type,
           'start_time', CAST(start_time AS STRING),
           'duration_min', CAST(duration_min AS STRING),
           'affected_customers', CAST(affected_customers AS STRING),
           'cause', cause,
           'is_planned', CAST(is_planned_maintenance AS STRING),
           -- business rule from the Ontology (Page "Critical incident (Unity Ontology Demo)")
           'is_critical', CAST((NOT is_planned_maintenance AND (affected_customers >= 1000 OR duration_min > 240)) AS STRING))
FROM ontology_demo.network.fact_network_incidents;

-- ---------------------------------------------------------------------
-- EDGES
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE ontology_demo.graph.edges (
  source STRING NOT NULL COMMENT 'node_id of the source node.',
  target STRING NOT NULL COMMENT 'node_id of the target node.',
  type STRING NOT NULL COMMENT 'Relationship type (type in Neo4j): OWNS, SUBSCRIBES_TO, SERVED_BY, LOCATED_IN, AFFECTS.'
)
COMMENT 'Directed edges of the instance knowledge graph. (Customer)-[OWNS]->(Line)-[SUBSCRIBES_TO]->(Plan); (Line)-[SERVED_BY]->(Cell)-[LOCATED_IN]->(Province); (Incident)-[AFFECTS]->(Cell).'
CLUSTER BY (type, target);

INSERT OVERWRITE ontology_demo.graph.edges
SELECT concat('cus:', customer_id), concat('lin:', line_id), 'OWNS'
FROM ontology_demo.customers.dim_line WHERE NOT startswith(customer_id, 'TST-')
UNION ALL
SELECT concat('lin:', line_id), concat('plan:', plan_id), 'SUBSCRIBES_TO'
FROM ontology_demo.customers.dim_line WHERE NOT startswith(customer_id, 'TST-')
UNION ALL
SELECT concat('lin:', line_id), concat('cel:', cell_id), 'SERVED_BY'
FROM ontology_demo.graph.line_cell_service
UNION ALL
SELECT concat('cel:', cell_id), concat('prov:', province), 'LOCATED_IN'
FROM ontology_demo.network.dim_cell
UNION ALL
SELECT concat('inc:', incident_id), concat('cel:', cell_id), 'AFFECTS'
FROM ontology_demo.network.fact_network_incidents;

-- ---------------------------------------------------------------------
-- 3-hop traversal as a Unity Catalog function (tool for Genie and for agents via MCP):
--   (Incident)-[AFFECTS]->(Cell)<-[SERVED_BY]-(Line)<-[OWNS]-(Customer)
-- Cypher equivalent (Neo4j):
--   MATCH (i:Incident {node_id:$id})-[:AFFECTS]->(c:Cell)<-[:SERVED_BY]-(l:Line)<-[:OWNS]-(cl:Customer)
--   RETURN cl.node_id, cl.segment, count(l) AS lines
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION ontology_demo.graph.incident_impact(p_incident_id STRING)
RETURNS TABLE (
  customer_id STRING, segment STRING, province STRING,
  affected_lines BIGINT, monthly_service_revenue_eur DECIMAL(15,2)
)
COMMENT 'Business impact of a network incident traversing the knowledge graph: Incident -AFFECTS-> Cell <-SERVED_BY- Line <-OWNS- Customer. Returns the affected customers, how many of their lines use that cell, and their service revenue (official definition: SERVICE_FEE + ADDITIONAL_USAGE + ROAMING, excluding VAT) for the month of the incident.'
RETURN
  WITH cell AS (
    SELECT target AS cel FROM ontology_demo.graph.edges
    WHERE type = 'AFFECTS' AND source = concat('inc:', p_incident_id)
  ),
  lines AS (
    SELECT a.source AS lin FROM ontology_demo.graph.edges a JOIN cell ON a.target = cell.cel
    WHERE a.type = 'SERVED_BY'
  ),
  customers AS (
    SELECT t.source AS cus, t.target AS lin FROM ontology_demo.graph.edges t JOIN lines ON t.target = lines.lin
    WHERE t.type = 'OWNS'
  ),
  incident_month AS (
    SELECT date_trunc('MONTH', start_time)::date AS m FROM ontology_demo.network.fact_network_incidents
    WHERE incident_id = p_incident_id
  )
  SELECT substr(c.cus, 5) AS customer_id, d.segment, d.province,
         count(DISTINCT c.lin) AS affected_lines,
         CAST(coalesce(sum(f.amount_eur), 0) AS DECIMAL(15,2)) AS monthly_service_revenue_eur
  FROM customers c
  JOIN ontology_demo.customers.dim_customer d ON d.customer_id = substr(c.cus, 5)
  CROSS JOIN incident_month im
  LEFT JOIN ontology_demo.finance.fact_monthly_billing f
    ON f.line_id = substr(c.lin, 5) AND f.month = im.m
   AND f.charge_type IN ('SERVICE_FEE', 'ADDITIONAL_USAGE', 'ROAMING')
  GROUP BY ALL;

-- Summary view: critical incidents with their impact according to the graph
CREATE OR REPLACE VIEW ontology_demo.graph.v_critical_incident_impact (
  incident_id, cell_id, start_time, duration_min,
  affected_customers COMMENT 'Estimated affected customers reported by the NETWORK systems (incident data; includes customers not identified in the graph).',
  cause, incident_type, province, technology,
  identified_lines COMMENT 'Lines of customers served by the affected cell (graph traversal).',
  identified_customers COMMENT 'Customers holding those lines (all segments).',
  enterprise_customers COMMENT 'How many of the identified customers are in the Enterprise segment.',
  monthly_service_revenue_eur COMMENT 'Service revenue of the incident month for ALL identified customers (all segments), excluding VAT.',
  enterprise_monthly_revenue_eur COMMENT 'Service revenue of the incident month ONLY for the identified Enterprise customers, excluding VAT.'
)
COMMENT 'CRITICAL incidents (Ontology rule: not planned and >=1,000 affected customers or >4 h) with the impact computed by traversing the knowledge graph. For the LIST of customers affected by an incident, use the function ontology_demo.graph.incident_impact(incident_id).'
AS
WITH crit AS (
  SELECT i.incident_id, i.cell_id, i.start_time, i.duration_min, i.affected_customers, i.cause, i.incident_type,
         c.province, c.technology
  FROM ontology_demo.network.fact_network_incidents i JOIN ontology_demo.network.dim_cell c USING (cell_id)
  WHERE NOT i.is_planned_maintenance AND (i.affected_customers >= 1000 OR i.duration_min > 240)
),
lin AS (
  SELECT cr.incident_id, s.line_id, l.customer_id, d.segment, date_trunc('MONTH', cr.start_time)::date AS m
  FROM crit cr
  JOIN ontology_demo.graph.line_cell_service s ON s.cell_id = cr.cell_id
  JOIN ontology_demo.customers.dim_line l ON l.line_id = s.line_id
  JOIN ontology_demo.customers.dim_customer d ON d.customer_id = l.customer_id
),
revenue_by_incident AS (
  SELECT lin.incident_id, sum(f.amount_eur) AS revenue,
         sum(f.amount_eur) FILTER (WHERE lin.segment = 'Enterprise') AS enterprise_revenue
  FROM lin JOIN ontology_demo.finance.fact_monthly_billing f
    ON f.line_id = lin.line_id AND f.month = lin.m AND f.charge_type IN ('SERVICE_FEE', 'ADDITIONAL_USAGE', 'ROAMING')
  GROUP BY 1
)
SELECT cr.incident_id, cr.cell_id, cr.start_time, cr.duration_min, cr.affected_customers, cr.cause, cr.incident_type,
       cr.province, cr.technology,
       count(DISTINCT lin.line_id),
       count(DISTINCT lin.customer_id),
       count(DISTINCT CASE WHEN lin.segment = 'Enterprise' THEN lin.customer_id END),
       CAST(coalesce(max(revenue_by_incident.revenue), 0) AS DECIMAL(15,2)),
       CAST(coalesce(max(revenue_by_incident.enterprise_revenue), 0) AS DECIMAL(15,2))
FROM crit cr
LEFT JOIN lin ON lin.incident_id = cr.incident_id
LEFT JOIN revenue_by_incident ON revenue_by_incident.incident_id = cr.incident_id
GROUP BY ALL;

-- Governance: the schema belongs to the Network domain (its tables inherit it)
SET TAG ON SCHEMA ontology_demo.graph `Unity Ontology Demo/Network`;
