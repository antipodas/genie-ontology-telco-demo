# Regulatory levy planning rates (Unity Ontology Demo)

Finance document of Viewo Telecom (fictional operator, synthetic data) to import into the
Ontology Manager with **Import knowledge**. Until it is imported, this knowledge only exists in the
notebook `01_Financial_KPI_Handbook` (learned knowledge). Once imported it becomes a Page of the
Finance domain (modeled knowledge), which carries more authority.

## Definition

Finance plans each fiscal year with a fixed rate per levy. The table `ontology_demo.finance.ref_regulatory_levies`
only stores the rate in force today, so it is not useful for earlier years.

| Levy | 2024 | 2025 | 2026 |
|---|---|---|---|
| Audiovisual Fund contribution | 0.90 % | 1.20 % | 1.50 % |
| CNMC general operator levy | 0.08 % | 0.10 % | 0.10 % |

**Calculation base:** service revenue (excluding device sales, activation fees and VAT), that is
``MEASURE(`Service revenue`)`` from the certified metric view `ontology_demo.finance.mv_revenue`.

**Synonyms:** planning rates, planned levy rates, planned audiovisual levy, Audiovisual Fund.

**Owner:** Finance Department · Management Control.
