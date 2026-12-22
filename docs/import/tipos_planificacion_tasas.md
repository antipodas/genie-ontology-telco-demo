# Tipos de planificación de tasas regulatorias (Unity Ontology Demo)

Documento de Finanzas de Viewo Telecom (operadora ficticia, datos sintéticos) para importar en
Ontology Manager con **Import knowledge**. Hasta que se importa, este conocimiento solo existe en el
notebook `01_Manual_KPIs_Financieros` (conocimiento aprendido). Al importarlo pasa a ser una Page del
dominio Finanzas (conocimiento modelado), que tiene más autoridad.

## Definición

Finanzas planifica cada ejercicio con un tipo fijo por tasa. La tabla `ontology_demo.finanzas.ref_tasas_regulatorias`
solo guarda el tipo vigente hoy, así que no sirve para ejercicios anteriores.

| Tasa | 2024 | 2025 | 2026 |
|---|---|---|---|
| Aportación al Fondo Audiovisual | 0,90 % | 1,20 % | 1,50 % |
| Tasa general de operadores | 0,08 % | 0,10 % | 0,10 % |

**Base de cálculo:** ingresos de servicio (sin venta de terminales, sin cuotas de alta, sin IVA), es decir
``MEASURE(`Ingresos de servicio`)`` de la metric view certificada `ontology_demo.finanzas.mv_ingresos`.

**Sinónimos:** planning rates, tipos de planificación, tasa audiovisual planificada, Fondo Audiovisual.

**Owner:** Dirección Financiera · Control de Gestión.
