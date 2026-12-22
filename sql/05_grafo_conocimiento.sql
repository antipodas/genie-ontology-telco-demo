-- =====================================================================
-- 05 · KNOWLEDGE GRAPH DE INSTANCIAS (complemento a Unity Ontology)
--
-- Unity Ontology = el SIGNIFICADO (qué es "churn", qué es una "incidencia crítica",
--                  qué fuente manda). Contexto gobernado para la IA.
-- Knowledge graph = las INSTANCIAS y sus relaciones (ESTE cliente, ESTA línea,
--                  ESTA celda, ESTA incidencia). Recorridos de varios saltos.
--
-- Formato "property graph" (nodos + aristas) en tablas Delta gobernadas por
-- Unity Catalog: se consulta con SQL y se puede cargar tal cual en Neo4j
-- (Neo4j Spark Connector o neo4j-admin import) si se quiere usar Cypher.
-- DATOS 100% SINTÉTICOS.
-- =====================================================================

CREATE SCHEMA IF NOT EXISTS ontology_demo.grafo
COMMENT 'Knowledge graph de INSTANCIAS (property graph: nodos + aristas) construido desde las tablas de Clientes y Red. Complementa a Unity Ontology: la Ontology aporta el significado y las reglas de negocio, el grafo aporta las relaciones entre instancias para recorridos de varios saltos. Exportable a Neo4j. Datos sintéticos.';

-- ---------------------------------------------------------------------
-- Relación que faltaba en el modelo relacional: qué celda da servicio a
-- cada línea móvil / IoT. Sintética y determinista: una celda de la
-- provincia del cliente, elegida por hash de la línea.
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE ontology_demo.grafo.linea_celda_servicio
COMMENT 'Celda de servicio principal de cada línea móvil o M2M/IoT activa (asignación sintética y determinista dentro de la provincia del cliente).'
AS
WITH celdas AS (
  SELECT celda_id, provincia,
         row_number() OVER (PARTITION BY provincia ORDER BY celda_id) - 1 AS rn,
         count(*) OVER (PARTITION BY provincia) AS n
  FROM ontology_demo.red.dim_celda
),
lineas AS (
  SELECT l.linea_id, c.provincia, pmod(hash(l.linea_id, 'celda'), 1000003) AS h
  FROM ontology_demo.clientes.dim_linea l
  JOIN ontology_demo.clientes.dim_cliente c USING (cliente_id)
  WHERE l.tipo_linea IN ('Movil Postpago', 'Movil Prepago', 'M2M/IoT')
    AND c.segmento <> 'Interno'
)
SELECT l.linea_id, ce.celda_id
FROM lineas l
JOIN celdas ce ON ce.provincia = l.provincia AND ce.rn = pmod(l.h, ce.n);

-- ---------------------------------------------------------------------
-- NODOS
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE ontology_demo.grafo.nodos (
  nodo_id STRING NOT NULL COMMENT 'Identificador único del nodo (prefijo por tipo: cli:, lin:, tar:, cel:, prov:, inc:).',
  tipo STRING NOT NULL COMMENT 'Etiqueta del nodo (label en Neo4j): Cliente, Linea, Tarifa, Celda, Provincia, Incidencia.',
  etiqueta STRING COMMENT 'Nombre legible del nodo.',
  propiedades MAP<STRING, STRING> COMMENT 'Propiedades del nodo (property graph).'
)
COMMENT 'Nodos del knowledge graph de instancias (property graph). Un nodo por cliente, línea, tarifa, celda, provincia e incidencia de red.'
CLUSTER BY (tipo);

INSERT OVERWRITE ontology_demo.grafo.nodos
SELECT concat('cli:', cliente_id), 'Cliente', cliente_id,
       map('segmento', segmento, 'provincia', provincia, 'canal_captacion', canal_captacion)
FROM ontology_demo.clientes.dim_cliente WHERE segmento <> 'Interno'
UNION ALL
SELECT concat('lin:', linea_id), 'Linea', linea_id,
       map('tipo_linea', tipo_linea, 'estado', estado_linea)
FROM ontology_demo.clientes.dim_linea WHERE NOT startswith(cliente_id, 'TST-')
UNION ALL
SELECT concat('tar:', tarifa_id), 'Tarifa', nombre_tarifa,
       map('tipo_linea', tipo_linea, 'cuota_mensual_eur', CAST(cuota_mensual_eur AS STRING))
FROM ontology_demo.clientes.dim_tarifa
UNION ALL
SELECT concat('cel:', celda_id), 'Celda', celda_id,
       map('tecnologia', tecnologia, 'tipo_emplazamiento', tipo_emplazamiento, 'provincia', provincia)
FROM ontology_demo.red.dim_celda
UNION ALL
SELECT concat('prov:', provincia), 'Provincia', provincia, map('comunidad_autonoma', comunidad_autonoma)
FROM ontology_demo.referencia.dim_provincia
UNION ALL
SELECT concat('inc:', incidencia_id), 'Incidencia', incidencia_id,
       map('tipo_incidencia', tipo_incidencia,
           'inicio', CAST(fecha_hora_inicio AS STRING),
           'duracion_min', CAST(duracion_min AS STRING),
           'clientes_afectados', CAST(clientes_afectados AS STRING),
           'causa', causa,
           'programada', CAST(es_mantenimiento_programado AS STRING),
           -- regla de negocio de la Ontology (Page "Incidencia crítica (Unity Ontology Demo)")
           'critica', CAST((NOT es_mantenimiento_programado AND (clientes_afectados >= 1000 OR duracion_min > 240)) AS STRING))
FROM ontology_demo.red.fact_incidencias_red;

-- ---------------------------------------------------------------------
-- ARISTAS
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE ontology_demo.grafo.aristas (
  origen STRING NOT NULL COMMENT 'nodo_id de origen.',
  destino STRING NOT NULL COMMENT 'nodo_id de destino.',
  relacion STRING NOT NULL COMMENT 'Tipo de relación (type en Neo4j): TITULAR_DE, CONTRATA, SERVIDA_POR, UBICADA_EN, AFECTA_A.'
)
COMMENT 'Aristas dirigidas del knowledge graph de instancias. (Cliente)-[TITULAR_DE]->(Linea)-[CONTRATA]->(Tarifa); (Linea)-[SERVIDA_POR]->(Celda)-[UBICADA_EN]->(Provincia); (Incidencia)-[AFECTA_A]->(Celda).'
CLUSTER BY (relacion, destino);

INSERT OVERWRITE ontology_demo.grafo.aristas
SELECT concat('cli:', cliente_id), concat('lin:', linea_id), 'TITULAR_DE'
FROM ontology_demo.clientes.dim_linea WHERE NOT startswith(cliente_id, 'TST-')
UNION ALL
SELECT concat('lin:', linea_id), concat('tar:', tarifa_id), 'CONTRATA'
FROM ontology_demo.clientes.dim_linea WHERE NOT startswith(cliente_id, 'TST-')
UNION ALL
SELECT concat('lin:', linea_id), concat('cel:', celda_id), 'SERVIDA_POR'
FROM ontology_demo.grafo.linea_celda_servicio
UNION ALL
SELECT concat('cel:', celda_id), concat('prov:', provincia), 'UBICADA_EN'
FROM ontology_demo.red.dim_celda
UNION ALL
SELECT concat('inc:', incidencia_id), concat('cel:', celda_id), 'AFECTA_A'
FROM ontology_demo.red.fact_incidencias_red;

-- ---------------------------------------------------------------------
-- Recorrido de 3 saltos como función de Unity Catalog (herramienta para
-- Genie y para agentes vía MCP):
--   (Incidencia)-[AFECTA_A]->(Celda)<-[SERVIDA_POR]-(Linea)<-[TITULAR_DE]-(Cliente)
-- Equivalente en Cypher (Neo4j):
--   MATCH (i:Incidencia {nodo_id:$id})-[:AFECTA_A]->(c:Celda)<-[:SERVIDA_POR]-(l:Linea)<-[:TITULAR_DE]-(cl:Cliente)
--   RETURN cl.nodo_id, cl.segmento, count(l) AS lineas
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION ontology_demo.grafo.impacto_incidencia(p_incidencia_id STRING)
RETURNS TABLE (
  cliente_id STRING, segmento STRING, provincia STRING,
  lineas_afectadas BIGINT, ingresos_servicio_mes_eur DECIMAL(15,2)
)
COMMENT 'Impacto de negocio de una incidencia de red recorriendo el knowledge graph: Incidencia -AFECTA_A-> Celda <-SERVIDA_POR- Línea <-TITULAR_DE- Cliente. Devuelve los clientes afectados, cuántas de sus líneas usa esa celda y sus ingresos de servicio (definición oficial: CUOTA_SERVICIO + CONSUMO_ADICIONAL + ROAMING, sin IVA) del mes de la incidencia.'
RETURN
  WITH celda AS (
    SELECT destino AS cel FROM ontology_demo.grafo.aristas
    WHERE relacion = 'AFECTA_A' AND origen = concat('inc:', p_incidencia_id)
  ),
  lineas AS (
    SELECT a.origen AS lin FROM ontology_demo.grafo.aristas a JOIN celda ON a.destino = celda.cel
    WHERE a.relacion = 'SERVIDA_POR'
  ),
  clientes AS (
    SELECT t.origen AS cli, t.destino AS lin FROM ontology_demo.grafo.aristas t JOIN lineas ON t.destino = lineas.lin
    WHERE t.relacion = 'TITULAR_DE'
  ),
  mes AS (
    SELECT date_trunc('MONTH', fecha_hora_inicio)::date AS m FROM ontology_demo.red.fact_incidencias_red
    WHERE incidencia_id = p_incidencia_id
  )
  SELECT substr(c.cli, 5) AS cliente_id, d.segmento, d.provincia,
         count(DISTINCT c.lin) AS lineas_afectadas,
         CAST(coalesce(sum(f.importe_eur), 0) AS DECIMAL(15,2)) AS ingresos_servicio_mes_eur
  FROM clientes c
  JOIN ontology_demo.clientes.dim_cliente d ON d.cliente_id = substr(c.cli, 5)
  CROSS JOIN mes
  LEFT JOIN ontology_demo.finanzas.fact_facturacion_mensual f
    ON f.linea_id = substr(c.lin, 5) AND f.mes = mes.m
   AND f.concepto IN ('CUOTA_SERVICIO', 'CONSUMO_ADICIONAL', 'ROAMING')
  GROUP BY ALL;

-- Vista de resumen: incidencias críticas con su impacto según el grafo
CREATE OR REPLACE VIEW ontology_demo.grafo.v_impacto_incidencias_criticas (
  incidencia_id, celda_id, fecha_hora_inicio, duracion_min,
  clientes_afectados COMMENT 'Clientes afectados estimados por los sistemas de RED (dato de la incidencia; incluye clientes no identificados en el grafo).',
  causa, tipo_incidencia, provincia, tecnologia,
  lineas_identificadas COMMENT 'Líneas de clientes servidas por la celda afectada (recorrido del grafo).',
  clientes_identificados COMMENT 'Clientes titulares de esas líneas (todos los segmentos).',
  clientes_gran_empresa COMMENT 'Cuántos de los clientes identificados son del segmento Gran Empresa.',
  ingresos_servicio_mes_eur COMMENT 'Ingresos de servicio del mes de la incidencia de TODOS los clientes identificados (todos los segmentos), sin IVA.',
  ingresos_gran_empresa_mes_eur COMMENT 'Ingresos de servicio del mes de la incidencia SOLO de los clientes Gran Empresa identificados, sin IVA.'
)
COMMENT 'Incidencias CRÍTICAS (regla de la Ontology: no programada y ≥1.000 clientes afectados o >4 h) con el impacto calculado recorriendo el knowledge graph. Para la LISTA de clientes afectados de una incidencia usa la función ontology_demo.grafo.impacto_incidencia(incidencia_id).'
AS
WITH crit AS (
  SELECT i.incidencia_id, i.celda_id, i.fecha_hora_inicio, i.duracion_min, i.clientes_afectados, i.causa, i.tipo_incidencia,
         c.provincia, c.tecnologia
  FROM ontology_demo.red.fact_incidencias_red i JOIN ontology_demo.red.dim_celda c USING (celda_id)
  WHERE NOT i.es_mantenimiento_programado AND (i.clientes_afectados >= 1000 OR i.duracion_min > 240)
),
lin AS (
  SELECT cr.incidencia_id, s.linea_id, l.cliente_id, d.segmento, date_trunc('MONTH', cr.fecha_hora_inicio)::date AS m
  FROM crit cr
  JOIN ontology_demo.grafo.linea_celda_servicio s ON s.celda_id = cr.celda_id
  JOIN ontology_demo.clientes.dim_linea l ON l.linea_id = s.linea_id
  JOIN ontology_demo.clientes.dim_cliente d ON d.cliente_id = l.cliente_id
),
ing AS (
  SELECT lin.incidencia_id, sum(f.importe_eur) AS ingresos,
         sum(f.importe_eur) FILTER (WHERE lin.segmento = 'Gran Empresa') AS ingresos_ge
  FROM lin JOIN ontology_demo.finanzas.fact_facturacion_mensual f
    ON f.linea_id = lin.linea_id AND f.mes = lin.m AND f.concepto IN ('CUOTA_SERVICIO', 'CONSUMO_ADICIONAL', 'ROAMING')
  GROUP BY 1
)
SELECT cr.incidencia_id, cr.celda_id, cr.fecha_hora_inicio, cr.duracion_min, cr.clientes_afectados, cr.causa, cr.tipo_incidencia,
       cr.provincia, cr.tecnologia,
       count(DISTINCT lin.linea_id),
       count(DISTINCT lin.cliente_id),
       count(DISTINCT CASE WHEN lin.segmento = 'Gran Empresa' THEN lin.cliente_id END),
       CAST(coalesce(max(ing.ingresos), 0) AS DECIMAL(15,2)),
       CAST(coalesce(max(ing.ingresos_ge), 0) AS DECIMAL(15,2))
FROM crit cr
LEFT JOIN lin ON lin.incidencia_id = cr.incidencia_id
LEFT JOIN ing ON ing.incidencia_id = cr.incidencia_id
GROUP BY ALL;

-- Gobierno: el esquema pertenece al dominio Red (lo heredan sus tablas)
SET TAG ON SCHEMA ontology_demo.grafo `Unity Ontology Demo/Red`;
