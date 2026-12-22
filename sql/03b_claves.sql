-- =====================================================================
-- 03b · Claves primarias y foráneas (informativas) en Unity Catalog
-- Genie usa estas relaciones para saber cómo se unen las tablas crudas,
-- en lugar de adivinarlo por el nombre de las columnas. Son informativas:
-- Databricks no las impone, así que solo se declaran las que se cumplen
-- (comprobado: claves únicas y sin huérfanos en los datos sintéticos).
-- Se ejecuta después de 02 (las tablas se recrean en cada despliegue).
-- =====================================================================

-- Claves primarias (la columna tiene que ser NOT NULL)
ALTER TABLE ontology_demo.referencia.dim_provincia ALTER COLUMN provincia SET NOT NULL;
ALTER TABLE ontology_demo.referencia.dim_provincia ADD CONSTRAINT pk_dim_provincia PRIMARY KEY (provincia);
ALTER TABLE ontology_demo.clientes.dim_cliente ALTER COLUMN cliente_id SET NOT NULL;
ALTER TABLE ontology_demo.clientes.dim_cliente ADD CONSTRAINT pk_dim_cliente PRIMARY KEY (cliente_id);
ALTER TABLE ontology_demo.clientes.dim_tarifa ALTER COLUMN tarifa_id SET NOT NULL;
ALTER TABLE ontology_demo.clientes.dim_tarifa ADD CONSTRAINT pk_dim_tarifa PRIMARY KEY (tarifa_id);
ALTER TABLE ontology_demo.clientes.dim_linea ALTER COLUMN linea_id SET NOT NULL;
ALTER TABLE ontology_demo.clientes.dim_linea ADD CONSTRAINT pk_dim_linea PRIMARY KEY (linea_id);
ALTER TABLE ontology_demo.clientes.fact_parque_mensual ALTER COLUMN linea_id SET NOT NULL;
ALTER TABLE ontology_demo.clientes.fact_parque_mensual ALTER COLUMN mes SET NOT NULL;
ALTER TABLE ontology_demo.clientes.fact_parque_mensual ADD CONSTRAINT pk_fact_parque_mensual PRIMARY KEY (linea_id, mes);
ALTER TABLE ontology_demo.finanzas.fact_facturacion_mensual ALTER COLUMN factura_linea_id SET NOT NULL;
ALTER TABLE ontology_demo.finanzas.fact_facturacion_mensual ADD CONSTRAINT pk_fact_facturacion_mensual PRIMARY KEY (factura_linea_id);
ALTER TABLE ontology_demo.finanzas.dim_calendario ALTER COLUMN fecha SET NOT NULL;
ALTER TABLE ontology_demo.finanzas.dim_calendario ADD CONSTRAINT pk_dim_calendario PRIMARY KEY (fecha);
ALTER TABLE ontology_demo.finanzas.ref_tasas_regulatorias ALTER COLUMN codigo_tasa SET NOT NULL;
ALTER TABLE ontology_demo.finanzas.ref_tasas_regulatorias ADD CONSTRAINT pk_ref_tasas_regulatorias PRIMARY KEY (codigo_tasa);
ALTER TABLE ontology_demo.clientes.fact_encuestas_nps ALTER COLUMN encuesta_id SET NOT NULL;
ALTER TABLE ontology_demo.clientes.fact_encuestas_nps ADD CONSTRAINT pk_fact_encuestas_nps PRIMARY KEY (encuesta_id);
ALTER TABLE ontology_demo.red.dim_celda ALTER COLUMN celda_id SET NOT NULL;
ALTER TABLE ontology_demo.red.dim_celda ADD CONSTRAINT pk_dim_celda PRIMARY KEY (celda_id);
ALTER TABLE ontology_demo.red.fact_incidencias_red ALTER COLUMN incidencia_id SET NOT NULL;
ALTER TABLE ontology_demo.red.fact_incidencias_red ADD CONSTRAINT pk_fact_incidencias_red PRIMARY KEY (incidencia_id);

-- Claves foráneas: cómo se relacionan las tablas
ALTER TABLE ontology_demo.clientes.dim_cliente ADD CONSTRAINT fk_cliente_provincia FOREIGN KEY (provincia) REFERENCES ontology_demo.referencia.dim_provincia;
ALTER TABLE ontology_demo.clientes.dim_linea ADD CONSTRAINT fk_linea_cliente FOREIGN KEY (cliente_id) REFERENCES ontology_demo.clientes.dim_cliente;
ALTER TABLE ontology_demo.clientes.dim_linea ADD CONSTRAINT fk_linea_tarifa FOREIGN KEY (tarifa_id) REFERENCES ontology_demo.clientes.dim_tarifa;
ALTER TABLE ontology_demo.clientes.fact_parque_mensual ADD CONSTRAINT fk_parque_linea FOREIGN KEY (linea_id) REFERENCES ontology_demo.clientes.dim_linea;
ALTER TABLE ontology_demo.clientes.fact_parque_mensual ADD CONSTRAINT fk_parque_cliente FOREIGN KEY (cliente_id) REFERENCES ontology_demo.clientes.dim_cliente;
ALTER TABLE ontology_demo.clientes.fact_parque_mensual ADD CONSTRAINT fk_parque_mes FOREIGN KEY (mes) REFERENCES ontology_demo.finanzas.dim_calendario;
ALTER TABLE ontology_demo.finanzas.fact_facturacion_mensual ADD CONSTRAINT fk_facturacion_linea FOREIGN KEY (linea_id) REFERENCES ontology_demo.clientes.dim_linea;
ALTER TABLE ontology_demo.finanzas.fact_facturacion_mensual ADD CONSTRAINT fk_facturacion_cliente FOREIGN KEY (cliente_id) REFERENCES ontology_demo.clientes.dim_cliente;
ALTER TABLE ontology_demo.finanzas.fact_facturacion_mensual ADD CONSTRAINT fk_facturacion_mes FOREIGN KEY (mes) REFERENCES ontology_demo.finanzas.dim_calendario;
ALTER TABLE ontology_demo.clientes.fact_encuestas_nps ADD CONSTRAINT fk_nps_cliente FOREIGN KEY (cliente_id) REFERENCES ontology_demo.clientes.dim_cliente;
ALTER TABLE ontology_demo.red.dim_celda ADD CONSTRAINT fk_celda_provincia FOREIGN KEY (provincia) REFERENCES ontology_demo.referencia.dim_provincia;
ALTER TABLE ontology_demo.red.fact_incidencias_red ADD CONSTRAINT fk_incidencia_celda FOREIGN KEY (celda_id) REFERENCES ontology_demo.red.dim_celda;

-- El caso "dos tablas llaman distinto a lo mismo": la extracción heredada de SAP BW usa
-- id_cliente / id_linea / imp_bruto / periodo (yyyyMM) para lo que el modelo actual llama
-- cliente_id / linea_id / importe_eur / mes. Se documenta la equivalencia en las columnas;
-- la tabla está deprecada, así que la fuente oficial sigue siendo fact_facturacion_mensual.
ALTER TABLE ontology_demo.legacy.facturacion_sap_bw ALTER COLUMN id_cliente COMMENT 'Equivale a clientes.dim_cliente.cliente_id (nombre heredado de SAP BW).';
ALTER TABLE ontology_demo.legacy.facturacion_sap_bw ALTER COLUMN id_linea COMMENT 'Equivale a clientes.dim_linea.linea_id (nombre heredado de SAP BW).';
ALTER TABLE ontology_demo.legacy.facturacion_sap_bw ALTER COLUMN imp_bruto COMMENT 'Importe CON IVA. No equivale a finanzas.fact_facturacion_mensual.importe_eur, que va sin IVA.';
ALTER TABLE ontology_demo.legacy.facturacion_sap_bw ALTER COLUMN periodo COMMENT 'Mes en formato yyyyMM (texto). Equivale a finanzas.fact_facturacion_mensual.mes (fecha, primer día del mes).';
