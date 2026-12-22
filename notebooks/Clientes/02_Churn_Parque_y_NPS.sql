-- Databricks notebook source
-- MAGIC %md
-- MAGIC # Unity Ontology Demo · Parque, churn y NPS (definiciones oficiales)
-- MAGIC **Propietario:** Dirección Comercial · Customer Intelligence
-- MAGIC **Uso:** informe mensual de retención para el Comité de Dirección.  
-- MAGIC > Demo con **datos sintéticos**: las cifras no son datos reales de Viewo Telecom.

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 1. Perímetro del parque
-- MAGIC - El parque oficial **excluye las líneas M2M/IoT** (se reportan en el negocio IoT) y las **cuentas internas** (`segmento = 'Interno'`, `cliente_id` TST-).
-- MAGIC - **Parque inicio de mes** = líneas con `activa_inicio_mes = TRUE` en `ontology_demo.clientes.fact_parque_mensual`.

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 2. Churn oficial = churn VOLUNTARIO
-- MAGIC **Tasa de churn mensual = bajas voluntarias del mes / parque a inicio de mes.**
-- MAGIC
-- MAGIC | motivo_baja | ¿Cuenta como churn? |
-- MAGIC |---|---|
-- MAGIC | PORTABILIDAD_SALIENTE | ✅ Sí |
-- MAGIC | BAJA_VOLUNTARIA | ✅ Sí |
-- MAGIC | IMPAGO | ❌ No, es *churn involuntario*, lo gestiona Riesgos y se reporta aparte |
-- MAGIC | MIGRACION_PREPAGO_POSTPAGO | ❌ No, el cliente se queda, solo cambia de producto |
-- MAGIC | CAMBIO_TITULAR | ❌ No, la línea sigue en Viewo Telecom |
-- MAGIC
-- MAGIC - Para un periodo de varios meses, "churn mensual medio" = bajas voluntarias del periodo / suma de los parques a inicio de cada mes.
-- MAGIC - Referencias: 2024 = **0,59 %**, 2025 = **0,65 %** mensual.
-- MAGIC - Métrica certificada: `ontology_demo.clientes.mv_churn` → `MEASURE(\`Tasa de churn\`)`.

-- COMMAND ----------

SELECT c.anio,
       round(100 * count(1) FILTER (WHERE p.es_baja_mes AND p.motivo_baja IN ('PORTABILIDAD_SALIENTE','BAJA_VOLUNTARIA'))
                 / count(1) FILTER (WHERE p.activa_inicio_mes), 3) AS churn_mensual_pct
FROM ontology_demo.clientes.fact_parque_mensual p
JOIN ontology_demo.finanzas.dim_calendario c ON c.fecha = p.mes
WHERE p.segmento <> 'Interno' AND p.tipo_linea <> 'M2M/IoT'
GROUP BY c.anio
ORDER BY 1

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 3. NPS (Net Promoter Score)
-- MAGIC - **NPS = % promotores (9-10) − % detractores (0-6)**, escala −100 a +100.
-- MAGIC - **No** es la media de la puntuación (la media ronda 7 y no significa nada para el Comité).
-- MAGIC - Excluir encuestas de cuentas internas (TST-).
-- MAGIC - El canal **Call center** es el gran detractor: NPS muy negativo (≈ −18) frente a ≈ +12/+14 en Tienda y Email.

-- COMMAND ----------

SELECT canal_encuesta,
       round((count_if(puntuacion >= 9) - count_if(puntuacion <= 6)) * 100.0 / count(*), 1) AS nps
FROM ontology_demo.clientes.fact_encuestas_nps
WHERE cliente_id NOT LIKE 'TST-%' AND year(fecha_encuesta) = 2025
GROUP BY canal_encuesta
ORDER BY nps DESC

-- COMMAND ----------

-- MAGIC %md
-- MAGIC ## 4. Competencia
-- MAGIC - Las portabilidades salientes se analizan por `operador_destino`. **Orbital Móvil** es el principal captador de nuestras líneas.
