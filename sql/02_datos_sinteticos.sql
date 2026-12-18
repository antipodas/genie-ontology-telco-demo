-- =====================================================================
-- 02 · Datos sintéticos de Viewo Telecom
-- Ventana de datos: enero 2024 -> octubre 2026 (ejercicio = año natural)
-- Generación determinista con hash() -> siempre salen los mismos números
-- =====================================================================

-- ---------- Referencia: provincias (con peso para repartir clientes) ----------
CREATE OR REPLACE TABLE ontology_demo.referencia.dim_provincia AS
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
AS t(provincia, comunidad_autonoma, peso_desde, peso_hasta);

-- ---------- Clientes ----------
CREATE OR REPLACE TABLE ontology_demo.clientes.dim_cliente AS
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
       ELSE concat('CLI-', lpad(cast(b.id AS STRING), 7, '0')) END AS cliente_id,
  CASE WHEN b.id % 50 = 0 THEN 'Interno'
       WHEN b.r_seg < 0.72 THEN 'Residencial'
       WHEN b.r_seg < 0.90 THEN 'Autónomo/Pyme'
       ELSE 'Gran Empresa' END AS segmento,
  p.provincia,
  p.comunidad_autonoma,
  date_add(DATE'2012-01-01', cast(b.r_alta * datediff(DATE'2026-09-30', DATE'2012-01-01') AS INT)) AS fecha_alta_cliente,
  CASE WHEN b.r_canal < 38 THEN 'Tienda'
       WHEN b.r_canal < 70 THEN 'Online'
       WHEN b.r_canal < 88 THEN 'Televenta'
       ELSE 'Distribuidor' END AS canal_captacion
FROM base b
JOIN ontology_demo.referencia.dim_provincia p ON b.r_prov BETWEEN p.peso_desde AND p.peso_hasta;

-- ---------- Tarifas ----------
CREATE OR REPLACE TABLE ontology_demo.clientes.dim_tarifa AS
SELECT * FROM VALUES
  ('T01','Móvil 10GB','Movil Postpago',14.90, 12),
  ('T02','Móvil 50GB','Movil Postpago',22.90, 12),
  ('T03','Móvil Ilimitada','Movil Postpago',32.90, 24),
  ('T04','Prepago Recarga','Movil Prepago',9.90, 0),
  ('T05','Fibra 600Mb','Fibra',34.90, 12),
  ('T06','Fibra 1Gb','Fibra',44.90, 12),
  ('T07','TV Esencial','TV',12.90, 0),
  ('T08','TV Total','TV',24.90, 12),
  ('T09','IoT Conecta','M2M/IoT',1.90, 0),
  ('T10','IoT Flota','M2M/IoT',4.50, 24),
  ('T11','Empresa Móvil Pro','Movil Postpago',39.90, 24),
  ('T12','Fibra Empresa 1Gb','Fibra',69.90, 24)
AS t(tarifa_id, nombre_tarifa, tipo_linea, cuota_mensual_eur, meses_permanencia);

-- ---------- Líneas (móvil, fibra, TV, IoT) ----------
CREATE OR REPLACE TABLE ontology_demo.clientes.dim_linea AS
WITH c AS (
  SELECT cliente_id, segmento, fecha_alta_cliente,
         abs(hash(cliente_id,'nl')) % 100 AS r_n,
         abs(hash(cliente_id,'iot')) % 100 AS r_iot
  FROM ontology_demo.clientes.dim_cliente
),
std AS (
  SELECT cliente_id, segmento, fecha_alta_cliente, pos, 'STD' AS clase
  FROM c LATERAL VIEW explode(sequence(1, CASE WHEN r_n < 40 THEN 1 WHEN r_n < 75 THEN 2 WHEN r_n < 92 THEN 3 ELSE 4 END)) e AS pos
),
iot AS (
  SELECT cliente_id, segmento, fecha_alta_cliente, pos, 'IOT' AS clase
  FROM c LATERAL VIEW explode(sequence(1, 2 + r_iot % 8)) e AS pos
  WHERE (segmento = 'Gran Empresa' AND r_iot < 60) OR (segmento = 'Autónomo/Pyme' AND r_iot < 8)
),
todas AS (SELECT * FROM std UNION ALL SELECT * FROM iot),
r AS (
  SELECT *,
    row_number() OVER (ORDER BY cliente_id, clase, pos) AS rn,
    abs(hash(cliente_id, pos, clase, 'tipo')) % 100 AS r_tipo,
    abs(hash(cliente_id, pos, clase, 'tar')) % 100 AS r_tar,
    (abs(hash(cliente_id, pos, clase, 'act')) % 10000) / 10000.0 AS r_act,
    (abs(hash(cliente_id, pos, clase, 'baja')) % 10000) / 10000.0 AS r_baja,
    (abs(hash(cliente_id, pos, clase, 'fbaja')) % 10000) / 10000.0 AS r_fbaja,
    abs(hash(cliente_id, pos, clase, 'mot')) % 100 AS r_mot,
    abs(hash(cliente_id, pos, clase, 'dest')) % 100 AS r_dest
  FROM todas
),
tipo AS (
  SELECT *,
    CASE
      WHEN clase = 'IOT' THEN 'M2M/IoT'
      WHEN segmento = 'Interno' THEN 'Movil Postpago'
      WHEN segmento = 'Residencial' THEN CASE WHEN r_tipo < 38 THEN 'Movil Postpago' WHEN r_tipo < 53 THEN 'Movil Prepago' WHEN r_tipo < 81 THEN 'Fibra' ELSE 'TV' END
      ELSE CASE WHEN r_tipo < 55 THEN 'Movil Postpago' WHEN r_tipo < 60 THEN 'Movil Prepago' WHEN r_tipo < 90 THEN 'Fibra' ELSE 'TV' END
    END AS tipo_linea,
    date_add(fecha_alta_cliente, cast(r_act * datediff(DATE'2026-10-31', fecha_alta_cliente) AS INT)) AS fecha_activacion
  FROM r
),
tar AS (
  SELECT *,
    CASE
      WHEN tipo_linea = 'M2M/IoT' THEN CASE WHEN r_tar < 70 THEN 'T09' ELSE 'T10' END
      WHEN tipo_linea = 'Movil Prepago' THEN 'T04'
      WHEN tipo_linea = 'Movil Postpago' AND segmento = 'Gran Empresa' THEN CASE WHEN r_tar < 60 THEN 'T11' ELSE 'T03' END
      WHEN tipo_linea = 'Movil Postpago' THEN CASE WHEN r_tar < 35 THEN 'T01' WHEN r_tar < 75 THEN 'T02' ELSE 'T03' END
      WHEN tipo_linea = 'Fibra' AND segmento = 'Gran Empresa' THEN 'T12'
      WHEN tipo_linea = 'Fibra' THEN CASE WHEN r_tar < 55 THEN 'T05' ELSE 'T06' END
      ELSE CASE WHEN r_tar < 50 THEN 'T07' ELSE 'T08' END
    END AS tarifa_id,
    CASE tipo_linea WHEN 'Movil Prepago' THEN 0.45 WHEN 'Movil Postpago' THEN 0.30 WHEN 'Fibra' THEN 0.22 WHEN 'TV' THEN 0.30 ELSE 0.10 END
      * CASE WHEN segmento = 'Interno' THEN 0.2 ELSE 1 END AS p_baja
  FROM tipo
),
bajas AS (
  SELECT *,
    date_add(DATE'2024-01-01', cast(r_fbaja * datediff(DATE'2026-10-31', DATE'2024-01-01') AS INT)) AS fecha_baja_candidata
  FROM tar
)
SELECT
  concat('LIN-', lpad(cast(rn AS STRING), 8, '0')) AS linea_id,
  cliente_id,
  tipo_linea,
  tarifa_id,
  fecha_activacion,
  CASE WHEN r_baja < p_baja AND fecha_baja_candidata >= date_add(fecha_activacion, 31) THEN fecha_baja_candidata END AS fecha_baja,
  CASE WHEN r_baja < p_baja AND fecha_baja_candidata >= date_add(fecha_activacion, 31) THEN
    CASE WHEN tipo_linea = 'Movil Prepago' THEN
           CASE WHEN r_mot < 35 THEN 'PORTABILIDAD_SALIENTE' WHEN r_mot < 50 THEN 'BAJA_VOLUNTARIA' WHEN r_mot < 62 THEN 'IMPAGO' ELSE 'MIGRACION_PREPAGO_POSTPAGO' END
         ELSE
           CASE WHEN r_mot < 45 THEN 'PORTABILIDAD_SALIENTE' WHEN r_mot < 68 THEN 'BAJA_VOLUNTARIA' WHEN r_mot < 92 THEN 'IMPAGO' ELSE 'CAMBIO_TITULAR' END
    END END AS motivo_baja,
  CASE WHEN r_baja < p_baja AND fecha_baja_candidata >= date_add(fecha_activacion, 31) AND tipo_linea IN ('Movil Postpago','Movil Prepago','Fibra') AND r_mot < 45 THEN
    CASE WHEN r_dest < 34 THEN 'Orbital Móvil' WHEN r_dest < 61 THEN 'Vértice Telecom' WHEN r_dest < 83 THEN 'Púlsar' ELSE 'OMV low cost' END END AS operador_destino
FROM bajas;

ALTER TABLE ontology_demo.clientes.dim_linea ADD COLUMN estado_linea STRING;
UPDATE ontology_demo.clientes.dim_linea SET estado_linea = CASE WHEN fecha_baja IS NULL THEN 'ACTIVA' ELSE 'BAJA' END;

-- ---------- Parque mensual (foto de cada línea cada mes) ----------
CREATE OR REPLACE TABLE ontology_demo.clientes.fact_parque_mensual AS
WITH l AS (
  SELECT l.*, c.segmento
  FROM ontology_demo.clientes.dim_linea l JOIN ontology_demo.clientes.dim_cliente c USING (cliente_id)
  WHERE trunc(l.fecha_activacion, 'MM') <= DATE'2026-10-01'
    AND (l.fecha_baja IS NULL OR l.fecha_baja >= DATE'2024-01-01')
)
SELECT
  m AS mes,
  linea_id, cliente_id, segmento, tipo_linea, tarifa_id,
  (fecha_activacion < m) AS activa_inicio_mes,
  (trunc(fecha_activacion, 'MM') = m) AS es_alta_mes,
  (fecha_baja IS NOT NULL AND trunc(fecha_baja, 'MM') = m) AS es_baja_mes,
  CASE WHEN fecha_baja IS NOT NULL AND trunc(fecha_baja, 'MM') = m THEN motivo_baja END AS motivo_baja,
  CASE WHEN fecha_baja IS NOT NULL AND trunc(fecha_baja, 'MM') = m THEN operador_destino END AS operador_destino
FROM l LATERAL VIEW explode(sequence(
    greatest(trunc(fecha_activacion, 'MM'), DATE'2024-01-01'),
    least(trunc(coalesce(fecha_baja, DATE'2026-10-31'), 'MM'), DATE'2026-10-01'),
    INTERVAL 1 MONTH)) e AS m;

-- ---------- Facturación mensual (importes SIN IVA) ----------
CREATE OR REPLACE TABLE ontology_demo.finanzas.fact_facturacion_mensual AS
WITH p AS (
  SELECT p.mes, p.linea_id, p.cliente_id, p.segmento, p.tipo_linea, p.tarifa_id, p.es_alta_mes, p.es_baja_mes, p.motivo_baja,
         t.cuota_mensual_eur, t.meses_permanencia, l.fecha_activacion,
         CASE WHEN p.mes >= DATE'2026-01-01' THEN 1.077 WHEN p.mes >= DATE'2025-01-01' THEN 1.03 ELSE 1.0 END AS subida_precio,
         abs(hash(p.linea_id, p.mes, 'c1')) % 1000 AS r1,
         abs(hash(p.linea_id, p.mes, 'c2')) % 1000 AS r2,
         abs(hash(p.linea_id, p.mes, 'c3')) % 1000 AS r3
  FROM ontology_demo.clientes.fact_parque_mensual p
  JOIN ontology_demo.clientes.dim_tarifa t USING (tarifa_id)
  JOIN ontology_demo.clientes.dim_linea l USING (linea_id)
),
conceptos AS (
  SELECT mes, linea_id, cliente_id, tipo_linea, 'CUOTA_SERVICIO' AS concepto,
         CASE WHEN segmento = 'Interno' THEN 0.0 ELSE round(cuota_mensual_eur * subida_precio, 2) END AS importe_eur
  FROM p
  UNION ALL
  SELECT mes, linea_id, cliente_id, tipo_linea, 'CONSUMO_ADICIONAL', round(2 + (r1 % 160) / 10.0, 2)
  FROM p WHERE tipo_linea IN ('Movil Postpago','Movil Prepago') AND segmento <> 'Interno' AND r1 < 250
  UNION ALL
  SELECT mes, linea_id, cliente_id, tipo_linea, 'ROAMING', round(5 + (r2 % 400) / 10.0, 2)
  FROM p WHERE tipo_linea = 'Movil Postpago' AND segmento <> 'Interno'
            AND r2 < CASE WHEN month(mes) IN (7, 8) THEN 150 WHEN month(mes) IN (4, 12) THEN 60 ELSE 30 END
  UNION ALL
  SELECT mes, linea_id, cliente_id, tipo_linea, 'VENTA_TERMINAL', round(120 + (r3 * 7.3) % 980, 2)
  FROM p WHERE tipo_linea = 'Movil Postpago' AND segmento <> 'Interno'
            AND r3 < CASE WHEN month(mes) IN (11, 12) THEN 130 ELSE 65 END
  UNION ALL
  SELECT mes, linea_id, cliente_id, tipo_linea, 'CUOTA_ALTA', 39.90
  FROM p WHERE es_alta_mes AND tipo_linea IN ('Fibra','TV') AND segmento <> 'Interno' AND r1 >= 300
  UNION ALL
  SELECT mes, linea_id, cliente_id, tipo_linea, 'PENALIZACION_PERMANENCIA', round(60 + (r2 % 90), 2)
  FROM p WHERE es_baja_mes AND motivo_baja IN ('PORTABILIDAD_SALIENTE','BAJA_VOLUNTARIA')
            AND months_between(mes, trunc(fecha_activacion, 'MM')) < meses_permanencia AND r2 < 600
)
SELECT
  concat('FAC-', date_format(mes, 'yyyyMM'), '-', substr(linea_id, 5), '-', substr(concepto, 1, 3)) AS factura_linea_id,
  mes, linea_id, cliente_id, tipo_linea, concepto, importe_eur,
  CAST(1.50 AS DECIMAL(5,2)) AS tasa_audiovisual_pct
FROM conceptos;

-- ---------- Calendario de reporting (ejercicio = año natural, trimestres 1T25...) ----------
CREATE OR REPLACE TABLE ontology_demo.finanzas.dim_calendario AS
SELECT
  d AS fecha,
  trunc(d, 'MM') AS mes,
  year(d) AS anio,
  concat('T', quarter(d)) AS trimestre,
  concat(quarter(d), 'T', substr(cast(year(d) AS STRING), 3, 2)) AS trimestre_reporting,
  month(d) AS mes_num
FROM (SELECT explode(sequence(DATE'2024-01-01', DATE'2026-12-31', INTERVAL 1 DAY)) AS d);

-- ---------- Tasas regulatorias (solo guarda el valor VIGENTE) ----------
CREATE OR REPLACE TABLE ontology_demo.finanzas.ref_tasas_regulatorias AS
SELECT * FROM VALUES
  ('AUDIOVISUAL', 'Aportación a la financiación del Fondo Audiovisual', CAST(1.50 AS DECIMAL(5,2)), 'Ingresos de servicio (sin terminales, sin IVA)', DATE'2026-01-01'),
  ('CNMC_GENERAL', 'Tasa general de operadores CNMC', CAST(0.10 AS DECIMAL(5,2)), 'Ingresos de servicio (sin terminales, sin IVA)', DATE'2025-01-01'),
  ('NUMERACION', 'Tasa por reserva de numeración', CAST(0.03 AS DECIMAL(5,2)), 'Ingresos totales', DATE'2024-01-01')
AS t(codigo_tasa, nombre_tasa, porcentaje_vigente, base_calculo, fecha_ultima_actualizacion);

-- ---------- Encuestas NPS ----------
CREATE OR REPLACE TABLE ontology_demo.clientes.fact_encuestas_nps AS
WITH s AS (
  SELECT id,
         abs(hash(id,'cli')) % 40000 + 1 AS cli_n,
         date_add(DATE'2024-01-01', cast(abs(hash(id,'f')) % datediff(DATE'2026-10-31', DATE'2024-01-01') AS INT)) AS fecha,
         abs(hash(id,'canal')) % 100 AS r_canal,
         abs(hash(id,'score')) % 1000 AS r_score
  FROM range(1, 30001)
),
s2 AS (
  SELECT *,
    CASE WHEN r_canal < 35 THEN 'App' WHEN r_canal < 60 THEN 'Tienda' WHEN r_canal < 85 THEN 'Call center' ELSE 'Email' END AS canal_encuesta,
    -- la experiencia mejora ligeramente con el tiempo y el call center puntúa peor
    r_score + CAST(datediff(fecha, DATE'2024-01-01') / 8 AS INT) - CASE WHEN r_canal BETWEEN 60 AND 84 THEN 150 ELSE 0 END AS q
  FROM s
)
SELECT
  concat('ENC-', lpad(cast(id AS STRING), 6, '0')) AS encuesta_id,
  CASE WHEN cli_n % 50 = 0 THEN concat('TST-', lpad(cast(cli_n AS STRING), 6, '0')) ELSE concat('CLI-', lpad(cast(cli_n AS STRING), 7, '0')) END AS cliente_id,
  fecha AS fecha_encuesta,
  canal_encuesta,
  CASE WHEN q < 60 THEN 0 WHEN q < 110 THEN 2 WHEN q < 170 THEN 4 WHEN q < 250 THEN 5 WHEN q < 330 THEN 6
       WHEN q < 500 THEN 7 WHEN q < 690 THEN 8 WHEN q < 850 THEN 9 ELSE 10 END AS puntuacion
FROM s2;

-- ---------- Red: celdas ----------
CREATE OR REPLACE TABLE ontology_demo.red.dim_celda AS
WITH b AS (
  SELECT id, abs(hash(id,'prov')) % 100 AS r_prov, abs(hash(id,'tec')) % 100 AS r_tec, abs(hash(id,'emp')) % 100 AS r_emp
  FROM range(1, 4001)
)
SELECT concat('CEL-', lpad(cast(b.id AS STRING), 5, '0')) AS celda_id,
       p.provincia, p.comunidad_autonoma,
       CASE WHEN b.r_tec < 55 THEN '4G' WHEN b.r_tec < 88 THEN '5G NSA' ELSE '5G SA' END AS tecnologia,
       CASE WHEN b.r_emp < 68 THEN 'Urbano' ELSE 'Rural' END AS tipo_emplazamiento
FROM b JOIN ontology_demo.referencia.dim_provincia p ON b.r_prov BETWEEN p.peso_desde AND p.peso_hasta;

-- ---------- Red: incidencias ----------
CREATE OR REPLACE TABLE ontology_demo.red.fact_incidencias_red AS
WITH b AS (
  SELECT id,
         abs(hash(id,'cel')) % 4000 + 1 AS cel_n,
         abs(hash(id,'ini')) % (datediff(DATE'2026-10-31', DATE'2024-01-01') * 1440) AS min_ini,
         abs(hash(id,'tipo')) % 100 AS r_tipo,
         abs(hash(id,'prog')) % 100 AS r_prog,
         abs(hash(id,'dur')) % 1000 AS r_dur,
         abs(hash(id,'cli')) % 1000 AS r_cli,
         abs(hash(id,'causa')) % 100 AS r_causa
  FROM range(1, 20001)
),
c AS (
  SELECT *,
    CASE WHEN r_tipo < 42 THEN 'CORTE_TOTAL' ELSE 'DEGRADACION' END AS tipo_incidencia,
    (r_tipo < 42 AND r_prog < 38) AS es_mantenimiento_programado
  FROM b
)
SELECT
  concat('INC-', lpad(cast(id AS STRING), 6, '0')) AS incidencia_id,
  concat('CEL-', lpad(cast(cel_n AS STRING), 5, '0')) AS celda_id,
  CASE WHEN es_mantenimiento_programado
       THEN timestampadd(MINUTE, 60 + (r_dur % 180), CAST(date_add(DATE'2024-01-01', CAST(min_ini / 1440 AS INT)) AS TIMESTAMP))
       ELSE timestampadd(MINUTE, min_ini, TIMESTAMP'2024-01-01 00:00:00') END AS fecha_hora_inicio,
  tipo_incidencia,
  es_mantenimiento_programado,
  CASE WHEN es_mantenimiento_programado THEN 120 + (r_dur % 240)
       WHEN tipo_incidencia = 'CORTE_TOTAL' THEN 5 + CAST(pow(r_dur / 1000.0, 3) * 600 AS INT)
       ELSE 10 + (r_dur % 300) END AS duracion_min,
  CASE WHEN r_cli < 900 THEN 20 + r_cli ELSE 1000 + (r_cli - 900) * 60 END AS clientes_afectados,
  CASE WHEN es_mantenimiento_programado THEN 'Mantenimiento programado'
       WHEN r_causa < 30 THEN 'Fallo de energía' WHEN r_causa < 55 THEN 'Corte de fibra (transmisión)'
       WHEN r_causa < 75 THEN 'Fallo hardware' WHEN r_causa < 90 THEN 'Meteorología' ELSE 'Software / configuración' END AS causa
FROM c;

-- ---------- LEGACY: extracción heredada de SAP BW (con IVA y marzo-2025 duplicado) ----------
CREATE OR REPLACE TABLE ontology_demo.legacy.facturacion_sap_bw AS
SELECT date_format(mes, 'yyyyMM') AS periodo, linea_id AS id_linea, cliente_id AS id_cliente, concepto AS cod_concepto,
       round(importe_eur * 1.21, 2) AS imp_bruto, 'SAPBW' AS sistema_origen
FROM ontology_demo.finanzas.fact_facturacion_mensual
WHERE mes <= DATE'2025-12-01'
UNION ALL
SELECT date_format(mes, 'yyyyMM'), linea_id, cliente_id, concepto, round(importe_eur * 1.21, 2), 'SAPBW_RECARGA'
FROM ontology_demo.finanzas.fact_facturacion_mensual
WHERE mes = DATE'2025-03-01';

-- ---------- Recuento final ----------
SELECT 'dim_cliente' t, count(*) n FROM ontology_demo.clientes.dim_cliente
UNION ALL SELECT 'dim_linea', count(*) FROM ontology_demo.clientes.dim_linea
UNION ALL SELECT 'fact_parque_mensual', count(*) FROM ontology_demo.clientes.fact_parque_mensual
UNION ALL SELECT 'fact_facturacion_mensual', count(*) FROM ontology_demo.finanzas.fact_facturacion_mensual
UNION ALL SELECT 'fact_encuestas_nps', count(*) FROM ontology_demo.clientes.fact_encuestas_nps
UNION ALL SELECT 'fact_incidencias_red', count(*) FROM ontology_demo.red.fact_incidencias_red
UNION ALL SELECT 'facturacion_sap_bw', count(*) FROM ontology_demo.legacy.facturacion_sap_bw;
