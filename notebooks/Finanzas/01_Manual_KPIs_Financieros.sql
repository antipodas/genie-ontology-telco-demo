-- Databricks notebook source
-- MAGIC %md
-- MAGIC # Genie Ontology Demo · Manual de KPIs financieros y supuestos de planificación
-- MAGIC **Propietario:** Dirección Financiera · Control de Gestión
-- MAGIC **Estado:** vigente (revisado en el cierre del ejercicio 2025)  
-- MAGIC > Demo con **datos sintéticos**: las cifras no son datos reales de Viewo Telecom.
-- MAGIC
-- MAGIC Este notebook es la referencia de cómo Finanzas calcula los KPIs que se reportan al Comité de Dirección.
-- MAGIC Si un número no cuadra con este manual, **el manual manda**.

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 1. Ejercicio y calendario de reporting
-- MAGIC - El ejercicio de Viewo Telecom **coincide con el año natural** (1 de enero → 31 de diciembre).
-- MAGIC - Trimestres en formato de presentación de resultados: **1T25** = enero-marzo 2025, **2T25** = abril-junio 2025, etc.
-- MAGIC - "Enero-septiembre" (9M) = acumulado de los tres primeros trimestres.
-- MAGIC - Usar siempre `ontology_demo.finanzas.dim_calendario` (columnas `anio`, `trimestre`, `trimestre_reporting`).

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 2. Perímetro: cuentas internas y de prueba
-- MAGIC - Los clientes con `segmento = 'Interno'` (su `cliente_id` empieza por **TST-**) son líneas de empleados, laboratorio y pruebas de red.
-- MAGIC - **Se excluyen de TODOS los KPIs** (ingresos, ARPU, parque, churn, NPS). Facturan 0 € y distorsionan los ratios.

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 3. Ingresos de servicio vs ingresos totales
-- MAGIC | Concepto | ¿Es ingreso de servicio? |
-- MAGIC |---|---|
-- MAGIC | CUOTA_SERVICIO | Sí |
-- MAGIC | CONSUMO_ADICIONAL | Sí |
-- MAGIC | ROAMING | Sí |
-- MAGIC | VENTA_TERMINAL | **No** (venta de equipos, margen muy bajo) |
-- MAGIC | CUOTA_ALTA | **No** (one-off) |
-- MAGIC | PENALIZACION_PERMANENCIA | **No** (one-off) |
-- MAGIC
-- MAGIC Todos los importes de `fact_facturacion_mensual` van **sin IVA**.

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 4. ARPU (definición oficial de Finanzas)
-- MAGIC **ARPU = ingresos de servicio / líneas facturadas en el mes** (euros por línea y mes).
-- MAGIC - Se excluyen las líneas **M2M/IoT** (facturan ~2 € y hunden la media) y las cuentas internas.
-- MAGIC - Para un periodo de varios meses (p.ej. un año o un trimestre) se calcula como media ponderada: ingresos de servicio del periodo / líneas-mes del periodo.
-- MAGIC - Referencia: ARPU 2024 = **28,62 €**; 2025 = **29,59 €**.

-- COMMAND ----------

SELECT c.anio,
       round(sum(f.importe_eur) FILTER (WHERE f.concepto IN ('CUOTA_SERVICIO','CONSUMO_ADICIONAL','ROAMING') AND f.tipo_linea <> 'M2M/IoT')
           / count(DISTINCT f.linea_id || '|' || cast(f.mes AS STRING)) FILTER (WHERE f.tipo_linea <> 'M2M/IoT'), 2) AS arpu_eur
FROM ontology_demo.finanzas.fact_facturacion_mensual f
JOIN ontology_demo.finanzas.dim_calendario c ON c.fecha = f.mes
JOIN ontology_demo.clientes.dim_cliente cl ON cl.cliente_id = f.cliente_id
WHERE cl.segmento <> 'Interno'
GROUP BY c.anio
ORDER BY c.anio

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 5. Tasas regulatorias: tipos de PLANIFICACIÓN por ejercicio
-- MAGIC ⚠️ **Importante:** la tabla `ontology_demo.finanzas.ref_tasas_regulatorias` y la columna `tasa_audiovisual_pct` de `fact_facturacion_mensual`
-- MAGIC solo contienen el **porcentaje vigente hoy (ejercicio 2026)**. El ETL sobrescribe el histórico, así que **no sirven para años anteriores**.
-- MAGIC
-- MAGIC Para planificar, presupuestar o recalcular ejercicios anteriores, Finanzas usa estos tipos:
-- MAGIC
-- MAGIC ### Planning rates by year (tipos de planificación por ejercicio)
-- MAGIC | Tasa | 2024 | 2025 | 2026 |
-- MAGIC |---|---|---|---|
-- MAGIC | Aportación al Fondo Audiovisual | **0,90 %** | **1,20 %** | **1,50 %** |
-- MAGIC | Tasa general de operadores CNMC | 0,08 % | 0,10 % | 0,10 % |
-- MAGIC
-- MAGIC - Base de cálculo de ambas: **ingresos de servicio** (sin terminales, sin altas, sin penalizaciones, sin IVA).
-- MAGIC - Ejemplo: aportación al Fondo Audiovisual 2024 = 0,90 % × 14.219.646,50 € = **127.976,82 €**.

-- COMMAND ----------

SELECT c.anio,
       round(sum(f.importe_eur), 2) AS ingresos_servicio_eur,
       CASE c.anio WHEN 2024 THEN 0.90 WHEN 2025 THEN 1.20 ELSE 1.50 END AS tipo_planificacion_audiovisual_pct,
       round(sum(f.importe_eur) * CASE c.anio WHEN 2024 THEN 0.0090 WHEN 2025 THEN 0.0120 ELSE 0.0150 END, 2) AS aportacion_fondo_audiovisual_eur
FROM ontology_demo.finanzas.fact_facturacion_mensual f
JOIN ontology_demo.finanzas.dim_calendario c ON c.fecha = f.mes
WHERE f.concepto IN ('CUOTA_SERVICIO','CONSUMO_ADICIONAL','ROAMING')
GROUP BY c.anio
ORDER BY c.anio

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 6. Fuentes: cuál usar y cuál NO
-- MAGIC - ✅ **Fuente oficial:** `ontology_demo.finanzas.fact_facturacion_mensual` (sin IVA) y la metric view certificada `ontology_demo.finanzas.mv_ingresos`.
-- MAGIC - ❌ **NO usar** `ontology_demo.legacy.facturacion_sap_bw`: importes **con IVA (21 %)** y marzo 2025 cargado **dos veces**. Está deprecada.
