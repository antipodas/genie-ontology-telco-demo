-- =====================================================================
-- 04 · CONOCIMIENTO MODELADO: Metric Views (KPIs certificados)
-- Una metric view = definición ÚNICA y gobernada de un KPI en Unity Catalog.
-- Genie Ontology las trata como fuente de verdad (más autoridad que lo aprendido).
-- =====================================================================

-- Tabla gold auxiliar: minutos disponibles y minutos de corte por día/provincia/tecnología
CREATE OR REPLACE TABLE ontology_demo.red.agg_disponibilidad_diaria
COMMENT 'Gold: minutos disponibles y minutos de corte por día, provincia y tecnología. Base del KPI Disponibilidad de red.'
AS
WITH celdas AS (
  SELECT provincia, comunidad_autonoma, tecnologia, count(*) AS n_celdas FROM ontology_demo.red.dim_celda GROUP BY ALL
),
dias AS (SELECT explode(sequence(DATE'2024-01-01', DATE'2026-10-31', INTERVAL 1 DAY)) AS fecha),
cortes AS (
  SELECT to_date(i.fecha_hora_inicio) AS fecha, c.provincia, c.tecnologia,
         sum(CASE WHEN i.tipo_incidencia = 'CORTE_TOTAL' AND NOT i.es_mantenimiento_programado THEN i.duracion_min ELSE 0 END) AS minutos_corte_no_programado,
         sum(CASE WHEN i.tipo_incidencia = 'CORTE_TOTAL' AND i.es_mantenimiento_programado THEN i.duracion_min ELSE 0 END) AS minutos_corte_programado
  FROM ontology_demo.red.fact_incidencias_red i JOIN ontology_demo.red.dim_celda c USING (celda_id)
  GROUP BY ALL
)
SELECT d.fecha, ce.provincia, ce.comunidad_autonoma, ce.tecnologia, ce.n_celdas,
       ce.n_celdas * 1440 AS minutos_disponibles,
       coalesce(co.minutos_corte_no_programado, 0) AS minutos_corte_no_programado,
       coalesce(co.minutos_corte_programado, 0) AS minutos_corte_programado
FROM dias d CROSS JOIN celdas ce
LEFT JOIN cortes co ON co.fecha = d.fecha AND co.provincia = ce.provincia AND co.tecnologia = ce.tecnologia;

-- ---------------------------------------------------------------------
-- Ingresos y ARPU (Dirección Financiera)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW ontology_demo.finanzas.mv_ingresos
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
comment: "KPIs OFICIALES de ingresos y ARPU de Viewo Telecom (Dirección Financiera). Importes sin IVA. Excluye siempre las cuentas internas/de prueba (segmento Interno, cliente_id TST-). Ejercicio = año natural."
source: ontology_demo.finanzas.fact_facturacion_mensual
joins:
  - name: dim_cli
    source: ontology_demo.clientes.dim_cliente
    'on': source.cliente_id = dim_cli.cliente_id
  - name: dim_cal
    source: ontology_demo.finanzas.dim_calendario
    'on': source.mes = dim_cal.fecha
filter: dim_cli.segmento <> 'Interno'
dimensions:
  - name: Mes
    expr: source.mes
    comment: "Mes de facturación (primer día del mes)."
    synonyms: ["mes de facturación", "periodo"]
  - name: Año
    expr: dim_cal.anio
    comment: "Ejercicio de Viewo Telecom = año natural (enero-diciembre)."
    synonyms: ["ejercicio", "ejercicio fiscal", "año fiscal", "FY", "año natural"]
  - name: Trimestre
    expr: dim_cal.trimestre
    comment: "T1 = enero-marzo, T2 = abril-junio, T3 = julio-septiembre, T4 = octubre-diciembre."
    synonyms: ["quarter", "Q", "trimestre natural"]
  - name: Trimestre reporting
    expr: dim_cal.trimestre_reporting
    comment: "Formato de presentación de resultados de Viewo Telecom: 1T25 = enero-marzo 2025, 2T25 = abril-junio 2025."
    synonyms: ["1T25", "2T25", "3T25", "4T25", "periodo trimestral"]
  - name: Segmento
    expr: dim_cli.segmento
    synonyms: ["segmento de cliente", "tipo de cliente"]
  - name: Tipo de línea
    expr: source.tipo_linea
    synonyms: ["producto", "servicio", "tecnología de acceso"]
  - name: Concepto
    expr: source.concepto
    synonyms: ["concepto de factura"]
  - name: Provincia
    expr: dim_cli.provincia
  - name: Comunidad autónoma
    expr: dim_cli.comunidad_autonoma
    synonyms: ["CCAA", "región"]
measures:
  - name: Ingresos totales
    expr: SUM(source.importe_eur)
    comment: "Todo lo facturado sin IVA (incluye venta de terminales, cuotas de alta y penalizaciones)."
    synonyms: ["facturación total", "revenue total", "ventas totales"]
    format:
      type: currency
      currency_code: EUR
      decimal_places: {type: exact, places: 2}
  - name: Ingresos de servicio
    expr: SUM(source.importe_eur) FILTER (WHERE source.concepto IN ('CUOTA_SERVICIO', 'CONSUMO_ADICIONAL', 'ROAMING'))
    comment: "Ingresos recurrentes de servicio: CUOTA_SERVICIO + CONSUMO_ADICIONAL + ROAMING. Excluye VENTA_TERMINAL, CUOTA_ALTA y PENALIZACION_PERMANENCIA. Es la base de las tasas regulatorias."
    synonyms: ["service revenue", "ingresos recurrentes", "ingresos de servicios"]
    format:
      type: currency
      currency_code: EUR
      decimal_places: {type: exact, places: 2}
  - name: Venta de terminales
    expr: SUM(source.importe_eur) FILTER (WHERE source.concepto = 'VENTA_TERMINAL')
    synonyms: ["ingresos por equipos", "venta de móviles", "handset revenue"]
    format:
      type: currency
      currency_code: EUR
  - name: Ingresos de servicio ARPU
    expr: SUM(source.importe_eur) FILTER (WHERE source.concepto IN ('CUOTA_SERVICIO', 'CONSUMO_ADICIONAL', 'ROAMING') AND source.tipo_linea <> 'M2M/IoT')
    comment: "Numerador del ARPU: ingresos de servicio sin líneas M2M/IoT."
  - name: Líneas-mes ARPU
    expr: COUNT(DISTINCT source.linea_id || '|' || CAST(source.mes AS STRING)) FILTER (WHERE source.tipo_linea <> 'M2M/IoT')
    comment: "Denominador del ARPU: líneas facturadas por mes (sin M2M/IoT)."
  - name: ARPU
    expr: MEASURE(`Ingresos de servicio ARPU`) / MEASURE(`Líneas-mes ARPU`)
    comment: "ARPU OFICIAL (Average Revenue Per User) en euros/línea/mes = ingresos de servicio (sin terminales, altas ni penalizaciones) / líneas facturadas por mes. Excluye M2M/IoT y cuentas internas. Para un año o trimestre es la media ponderada mensual."
    synonyms: ["ingreso medio por línea", "average revenue per user", "ARPU mensual", "ARPL"]
    format:
      type: currency
      currency_code: EUR
      decimal_places: {type: exact, places: 2}
$$;

-- ---------------------------------------------------------------------
-- Parque y churn (Dirección Comercial)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW ontology_demo.clientes.mv_churn
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
comment: "KPIs OFICIALES de parque, altas, bajas y churn de Viewo Telecom (Dirección Comercial). Perímetro: excluye líneas M2M/IoT y cuentas internas (segmento Interno)."
source: ontology_demo.clientes.fact_parque_mensual
joins:
  - name: dim_cal
    source: ontology_demo.finanzas.dim_calendario
    'on': source.mes = dim_cal.fecha
filter: source.segmento <> 'Interno' AND source.tipo_linea <> 'M2M/IoT'
dimensions:
  - name: Mes
    expr: source.mes
  - name: Año
    expr: dim_cal.anio
    comment: "Ejercicio de Viewo Telecom = año natural (enero-diciembre)."
    synonyms: ["ejercicio", "ejercicio fiscal", "año fiscal", "FY", "año natural"]
  - name: Trimestre
    expr: dim_cal.trimestre
    comment: "T1 = enero-marzo, T2 = abril-junio, T3 = julio-septiembre, T4 = octubre-diciembre."
    synonyms: ["quarter", "Q", "trimestre natural"]
  - name: Trimestre reporting
    expr: dim_cal.trimestre_reporting
    comment: "Formato de presentación de resultados de Viewo Telecom: 1T25 = enero-marzo 2025, 2T25 = abril-junio 2025."
    synonyms: ["1T25", "2T25", "3T25", "4T25", "periodo trimestral"]
  - name: Segmento
    expr: source.segmento
  - name: Tipo de línea
    expr: source.tipo_linea
    synonyms: ["producto", "servicio"]
  - name: Motivo de baja
    expr: source.motivo_baja
  - name: Operador destino
    expr: source.operador_destino
    synonyms: ["competidor", "operador receptor"]
measures:
  - name: Parque inicio de mes
    expr: COUNT(1) FILTER (WHERE source.activa_inicio_mes)
    comment: "Líneas activas el día 1 del mes. Para un periodo de varios meses es la suma de los parques iniciales de cada mes."
    synonyms: ["parque", "base de clientes", "líneas activas"]
  - name: Altas
    expr: COUNT(1) FILTER (WHERE source.es_alta_mes)
    synonyms: ["activaciones", "captación", "gross adds"]
  - name: Bajas voluntarias
    expr: COUNT(1) FILTER (WHERE source.es_baja_mes AND source.motivo_baja IN ('PORTABILIDAD_SALIENTE', 'BAJA_VOLUNTARIA'))
    comment: "Bajas que cuentan como churn: PORTABILIDAD_SALIENTE + BAJA_VOLUNTARIA."
  - name: Bajas por impago
    expr: COUNT(1) FILTER (WHERE source.es_baja_mes AND source.motivo_baja = 'IMPAGO')
    comment: "Churn involuntario. Se reporta aparte y NO forma parte de la tasa de churn oficial."
    synonyms: ["churn involuntario"]
  - name: Bajas totales
    expr: COUNT(1) FILTER (WHERE source.es_baja_mes)
    comment: "Todas las bajas, incluidas impago, migraciones prepago a postpago y cambios de titular. NO es churn."
  - name: Tasa de churn
    expr: MEASURE(`Bajas voluntarias`) / MEASURE(`Parque inicio de mes`)
    comment: "CHURN OFICIAL mensual = bajas voluntarias (portabilidad saliente + baja voluntaria) / parque a inicio de mes. Excluye IMPAGO, MIGRACION_PREPAGO_POSTPAGO y CAMBIO_TITULAR. Para un periodo de varios meses es el churn mensual medio ponderado."
    synonyms: ["churn", "tasa de fuga", "tasa de abandono", "churn rate", "churn mensual"]
    format:
      type: percentage
      decimal_places: {type: exact, places: 2}
$$;

-- ---------------------------------------------------------------------
-- NPS (Experiencia de cliente)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW ontology_demo.clientes.mv_nps
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
comment: "NPS OFICIAL de Viewo Telecom a partir de las encuestas de recomendación (0-10). Excluye cuentas internas."
source: ontology_demo.clientes.fact_encuestas_nps
joins:
  - name: dim_cli
    source: ontology_demo.clientes.dim_cliente
    'on': source.cliente_id = dim_cli.cliente_id
  - name: dim_cal
    source: ontology_demo.finanzas.dim_calendario
    'on': source.fecha_encuesta = dim_cal.fecha
filter: dim_cli.segmento <> 'Interno'
dimensions:
  - name: Fecha encuesta
    expr: source.fecha_encuesta
  - name: Mes
    expr: dim_cal.mes
  - name: Año
    expr: dim_cal.anio
    comment: "Ejercicio de Viewo Telecom = año natural (enero-diciembre)."
    synonyms: ["ejercicio", "ejercicio fiscal", "año fiscal", "FY", "año natural"]
  - name: Trimestre
    expr: dim_cal.trimestre
    comment: "T1 = enero-marzo, T2 = abril-junio, T3 = julio-septiembre, T4 = octubre-diciembre."
    synonyms: ["quarter", "Q", "trimestre natural"]
  - name: Trimestre reporting
    expr: dim_cal.trimestre_reporting
    comment: "Formato de presentación de resultados de Viewo Telecom: 1T25 = enero-marzo 2025, 2T25 = abril-junio 2025."
    synonyms: ["1T25", "2T25", "3T25", "4T25", "periodo trimestral"]
  - name: Canal de encuesta
    expr: source.canal_encuesta
    synonyms: ["canal", "punto de contacto"]
  - name: Segmento
    expr: dim_cli.segmento
measures:
  - name: Encuestas
    expr: COUNT(1)
    synonyms: ["respuestas", "número de encuestas"]
  - name: Promotores
    expr: COUNT(1) FILTER (WHERE source.puntuacion >= 9)
  - name: Detractores
    expr: COUNT(1) FILTER (WHERE source.puntuacion <= 6)
  - name: NPS
    expr: (MEASURE(`Promotores`) - MEASURE(`Detractores`)) * 100.0 / MEASURE(`Encuestas`)
    comment: "Net Promoter Score = % promotores (9-10) - % detractores (0-6). Escala de -100 a +100. NO es la media de la puntuación."
    synonyms: ["net promoter score", "índice de recomendación"]
    format:
      type: number
      decimal_places: {type: exact, places: 1}
  - name: Puntuación media
    expr: AVG(source.puntuacion)
    comment: "Media simple 0-10. Solo informativa: NO usar como NPS."
$$;

-- ---------------------------------------------------------------------
-- Disponibilidad de red (Operaciones de Red)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW ontology_demo.red.mv_disponibilidad_red
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
comment: "KPI OFICIAL de disponibilidad de red de Viewo Telecom (Operaciones de Red). Solo cuentan como indisponibilidad los cortes totales NO programados."
source: ontology_demo.red.agg_disponibilidad_diaria
joins:
  - name: dim_cal
    source: ontology_demo.finanzas.dim_calendario
    'on': source.fecha = dim_cal.fecha
dimensions:
  - name: Fecha
    expr: source.fecha
  - name: Mes
    expr: dim_cal.mes
  - name: Año
    expr: dim_cal.anio
    comment: "Ejercicio de Viewo Telecom = año natural (enero-diciembre)."
    synonyms: ["ejercicio", "ejercicio fiscal", "año fiscal", "FY", "año natural"]
  - name: Trimestre
    expr: dim_cal.trimestre
    comment: "T1 = enero-marzo, T2 = abril-junio, T3 = julio-septiembre, T4 = octubre-diciembre."
    synonyms: ["quarter", "Q", "trimestre natural"]
  - name: Trimestre reporting
    expr: dim_cal.trimestre_reporting
    comment: "Formato de presentación de resultados de Viewo Telecom: 1T25 = enero-marzo 2025, 2T25 = abril-junio 2025."
    synonyms: ["1T25", "2T25", "3T25", "4T25", "periodo trimestral"]
  - name: Provincia
    expr: source.provincia
  - name: Comunidad autónoma
    expr: source.comunidad_autonoma
    synonyms: ["CCAA", "región"]
  - name: Tecnología
    expr: source.tecnologia
    synonyms: ["4G", "5G", "generación de red"]
measures:
  - name: Minutos de corte no programado
    expr: SUM(source.minutos_corte_no_programado)
  - name: Minutos de mantenimiento programado
    expr: SUM(source.minutos_corte_programado)
  - name: Disponibilidad de red
    expr: 1 - SUM(source.minutos_corte_no_programado) / SUM(source.minutos_disponibles)
    comment: "Disponibilidad OFICIAL = 1 - minutos de corte total NO programado / minutos-celda disponibles. Las ventanas de mantenimiento programado NO penalizan."
    synonyms: ["disponibilidad", "uptime", "availability", "SLA de red"]
    format:
      type: percentage
      decimal_places: {type: exact, places: 4}
$$;
