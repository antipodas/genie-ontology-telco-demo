-- =====================================================================
-- 03 · Comentarios TÉCNICOS (lo que tiene cualquier empresa "normal")
-- Ojo: aquí NO ponemos las reglas de negocio (ARPU, churn, tasas...).
-- Esas viven en notebooks, queries y dashboards -> Unity Ontology las aprende.
-- =====================================================================
COMMENT ON TABLE ontology_demo.clientes.dim_cliente IS 'Maestro de clientes de Viewo Telecom (un registro por cliente).';
ALTER TABLE ontology_demo.clientes.dim_cliente ALTER COLUMN cliente_id COMMENT 'Identificador de cliente. Formato CLI-NNNNNNN (clientes reales) o TST-NNNNNN.';
ALTER TABLE ontology_demo.clientes.dim_cliente ALTER COLUMN segmento COMMENT 'Segmento comercial: Residencial, Autónomo/Pyme, Gran Empresa, Interno.';
ALTER TABLE ontology_demo.clientes.dim_cliente ALTER COLUMN fecha_alta_cliente COMMENT 'Fecha en que el cliente se dio de alta por primera vez.';
ALTER TABLE ontology_demo.clientes.dim_cliente ALTER COLUMN canal_captacion COMMENT 'Canal por el que se captó al cliente.';

COMMENT ON TABLE ontology_demo.clientes.dim_linea IS 'Líneas/servicios contratados (móvil postpago, prepago, fibra, TV, M2M/IoT). Una fila por línea.';
ALTER TABLE ontology_demo.clientes.dim_linea ALTER COLUMN motivo_baja COMMENT 'Motivo de la baja de la línea (nulo si sigue activa).';
ALTER TABLE ontology_demo.clientes.dim_linea ALTER COLUMN operador_destino COMMENT 'Operador al que se porta la línea en una portabilidad saliente.';

COMMENT ON TABLE ontology_demo.clientes.dim_tarifa IS 'Catálogo de tarifas con cuota mensual (sin IVA) y meses de permanencia.';

COMMENT ON TABLE ontology_demo.clientes.fact_parque_mensual IS 'Foto mensual del parque: una fila por línea y mes en que la línea existió.';
ALTER TABLE ontology_demo.clientes.fact_parque_mensual ALTER COLUMN mes COMMENT 'Primer día del mes de la foto.';
ALTER TABLE ontology_demo.clientes.fact_parque_mensual ALTER COLUMN activa_inicio_mes COMMENT 'TRUE si la línea estaba activa el día 1 del mes.';
ALTER TABLE ontology_demo.clientes.fact_parque_mensual ALTER COLUMN es_baja_mes COMMENT 'TRUE si la línea se dio de baja durante el mes.';
ALTER TABLE ontology_demo.clientes.fact_parque_mensual ALTER COLUMN es_alta_mes COMMENT 'TRUE si la línea se activó durante el mes.';

COMMENT ON TABLE ontology_demo.clientes.fact_encuestas_nps IS 'Respuestas a la encuesta de recomendación (0-10) por canal.';

COMMENT ON TABLE ontology_demo.finanzas.fact_facturacion_mensual IS 'Líneas de factura mensuales por línea y concepto. Importes en euros SIN IVA.';
ALTER TABLE ontology_demo.finanzas.fact_facturacion_mensual ALTER COLUMN concepto COMMENT 'Concepto facturado: CUOTA_SERVICIO, CONSUMO_ADICIONAL, ROAMING, VENTA_TERMINAL, CUOTA_ALTA, PENALIZACION_PERMANENCIA.';
ALTER TABLE ontology_demo.finanzas.fact_facturacion_mensual ALTER COLUMN importe_eur COMMENT 'Importe facturado en euros, sin IVA.';
ALTER TABLE ontology_demo.finanzas.fact_facturacion_mensual ALTER COLUMN tasa_audiovisual_pct COMMENT 'Porcentaje de aportación audiovisual aplicado (valor cargado por el ETL).';

COMMENT ON TABLE ontology_demo.finanzas.dim_calendario IS 'Calendario diario de reporting de Viewo Telecom: año, trimestre (T1-T4) y trimestre en formato de resultados (1T25).';
COMMENT ON TABLE ontology_demo.finanzas.ref_tasas_regulatorias IS 'Tasas regulatorias que paga Viewo Telecom. Contiene el porcentaje vigente de cada tasa.';

COMMENT ON TABLE ontology_demo.red.dim_celda IS 'Inventario de celdas/emplazamientos de red móvil.';
COMMENT ON TABLE ontology_demo.red.fact_incidencias_red IS 'Incidencias de red por celda: cortes totales y degradaciones, programadas o no.';

COMMENT ON TABLE ontology_demo.legacy.facturacion_sap_bw IS 'Extracción de facturación del antiguo SAP BW (periodo yyyyMM, imp_bruto).';
