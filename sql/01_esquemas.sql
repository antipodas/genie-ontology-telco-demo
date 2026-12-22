-- =====================================================================
-- 01 · Catálogo y esquemas de la demo Unity Ontology de Viewo Telecom (DATOS SINTÉTICOS)
-- Un esquema por dominio de negocio (buena práctica para Unity Ontology)
-- =====================================================================
CREATE CATALOG IF NOT EXISTS ontology_demo COMMENT 'Demo Unity Ontology - Viewo Telecom. ATENCIÓN: datos 100% sintéticos generados para la demo, no son datos reales de Viewo Telecom.';

CREATE SCHEMA IF NOT EXISTS ontology_demo.referencia COMMENT 'Datos de referencia compartidos (geografía) de Viewo Telecom.';
CREATE SCHEMA IF NOT EXISTS ontology_demo.clientes COMMENT 'Dominio Clientes: clientes, líneas, tarifas, parque mensual, bajas (churn) y encuestas NPS. Propietario: Dirección Comercial.';
CREATE SCHEMA IF NOT EXISTS ontology_demo.finanzas COMMENT 'Dominio Finanzas: facturación mensual, calendario de reporting (ejercicio = año natural, trimestres 1T-4T) y tasas regulatorias. Propietario: Dirección Financiera.';
CREATE SCHEMA IF NOT EXISTS ontology_demo.red COMMENT 'Dominio Red: celdas/emplazamientos e incidencias de red. Propietario: Dirección de Operaciones de Red.';
CREATE SCHEMA IF NOT EXISTS ontology_demo.legacy COMMENT 'OBSOLETO. Extracciones heredadas del antiguo SAP BW. No usar para reporting: importes con IVA y cargas duplicadas.';
