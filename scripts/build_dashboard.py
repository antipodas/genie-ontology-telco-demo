#!/usr/bin/env python3
"""Genera dashboard/dashboard.json (AI/BI) a partir de las metric views.

Las queries usan esquema.tabla (el catálogo lo pone --dataset-catalog ontology_demo).
"""
import json
import os

DATASETS = {
    "ds_kpis_fy": """SELECT
  (SELECT MEASURE(`ARPU`) FROM finanzas.mv_ingresos WHERE `Año` = 2025) AS arpu,
  (SELECT MEASURE(`Ingresos de servicio`) FROM finanzas.mv_ingresos WHERE `Año` = 2025) AS ingresos_servicio,
  (SELECT MEASURE(`Tasa de churn`) FROM clientes.mv_churn WHERE `Año` = 2025) AS churn,
  (SELECT MEASURE(`NPS`) FROM clientes.mv_nps WHERE `Año` = 2025) AS nps,
  (SELECT MEASURE(`Disponibilidad de red`) FROM red.mv_disponibilidad_red WHERE `Año` = 2025) AS disponibilidad""",
    "ds_ingresos_mes": """SELECT `Mes` AS mes, `Año` AS anio,
  MEASURE(`ARPU`) AS arpu,
  MEASURE(`Ingresos de servicio`) AS ingresos_servicio,
  MEASURE(`Venta de terminales`) AS venta_terminales
FROM finanzas.mv_ingresos GROUP BY ALL ORDER BY mes""",
    "ds_churn_mes": """SELECT `Mes` AS mes, `Año` AS anio,
  MEASURE(`Tasa de churn`) AS churn,
  MEASURE(`Bajas voluntarias`) AS bajas_voluntarias,
  MEASURE(`Bajas por impago`) AS bajas_impago
FROM clientes.mv_churn GROUP BY ALL ORDER BY mes""",
    "ds_nps_canal": """SELECT `Canal de encuesta` AS canal, `Año` AS anio, MEASURE(`NPS`) AS nps, MEASURE(`Encuestas`) AS encuestas
FROM clientes.mv_nps WHERE `Año` = 2025 GROUP BY ALL ORDER BY nps DESC""",
    "ds_aportacion": """SELECT `Año` AS anio,
  MEASURE(`Ingresos de servicio`) AS ingresos_servicio,
  CASE `Año` WHEN 2024 THEN 0.009 WHEN 2025 THEN 0.012 ELSE 0.015 END AS tipo_planificacion_audiovisual,
  MEASURE(`Ingresos de servicio`) * CASE `Año` WHEN 2024 THEN 0.009 WHEN 2025 THEN 0.012 ELSE 0.015 END AS aportacion_fondo_audiovisual
FROM finanzas.mv_ingresos GROUP BY ALL ORDER BY anio""",
    "ds_red_mes": """SELECT `Mes` AS mes, `Año` AS anio, MEASURE(`Disponibilidad de red`) AS disponibilidad,
  MEASURE(`Minutos de corte no programado`) AS minutos_corte
FROM red.mv_disponibilidad_red GROUP BY ALL ORDER BY mes""",
}

EUR = {"type": "number-currency", "currencyCode": "EUR", "decimalPlaces": {"type": "exact", "places": 2}}
EUR_M = {"type": "number-currency", "currencyCode": "EUR", "abbreviation": "compact", "decimalPlaces": {"type": "max", "places": 2}}
PCT2 = {"type": "number-percent", "decimalPlaces": {"type": "exact", "places": 2}}
PCT4 = {"type": "number-percent", "decimalPlaces": {"type": "exact", "places": 3}}
NUM1 = {"type": "number", "decimalPlaces": {"type": "exact", "places": 1}}


def text(name, lines, x, y, w, h):
    return {"widget": {"name": name, "multilineTextboxSpec": {"lines": lines}}, "position": {"x": x, "y": y, "width": w, "height": h}}


def counter(name, title, field, fmt, x, y):
    return {"widget": {"name": name,
                       "queries": [{"name": "main_query", "query": {"datasetName": "ds_kpis_fy",
                                    "fields": [{"name": field, "expression": f"`{field}`"}], "disaggregated": True}}],
                       "spec": {"version": 2, "widgetType": "counter",
                                "encodings": {"value": {"fieldName": field, "displayName": title, "format": fmt}},
                                "frame": {"showTitle": True, "title": title}}},
            "position": {"x": x, "y": y, "width": 3, "height": 3}}


def chart(name, kind, title, ds, xfield, yfields, x, y, w=6, h=5, xtype="temporal", desc=None):
    fields = [{"name": xfield, "expression": f"`{xfield}`"}] + [{"name": f, "expression": f"`{f}`"} for f, _, _ in yfields]
    if len(yfields) == 1:
        f, dn, fmt = yfields[0]
        yenc = {"fieldName": f, "displayName": dn, "scale": {"type": "quantitative"}, "format": fmt}
    else:
        yenc = {"scale": {"type": "quantitative"}, "fields": [{"fieldName": f, "displayName": dn} for f, dn, _ in yfields]}
    frame = {"showTitle": True, "title": title}
    if desc:
        frame.update({"showDescription": True, "description": desc})
    return {"widget": {"name": name,
                       "queries": [{"name": "main_query", "query": {"datasetName": ds, "fields": fields, "disaggregated": True}}],
                       "spec": {"version": 3, "widgetType": kind,
                                "encodings": {"x": {"fieldName": xfield, "displayName": xfield, "scale": {"type": xtype}}, "y": yenc},
                                "frame": frame}},
            "position": {"x": x, "y": y, "width": w, "height": h}}


def table(name, title, ds, cols, x, y, w=6, h=5):
    return {"widget": {"name": name,
                       "queries": [{"name": "main_query", "query": {"datasetName": ds,
                                    "fields": [{"name": c, "expression": f"`{c}`"} for c, _, _ in cols], "disaggregated": True}}],
                       "spec": {"version": 2, "widgetType": "table",
                                "encodings": {"columns": [dict({"fieldName": c, "displayName": dn}, **({"format": f} if f else {})) for c, dn, f in cols]},
                                "frame": {"showTitle": True, "title": title}}},
            "position": {"x": x, "y": y, "width": w, "height": h}}


layout = [
    text("titulo", ["# Unity Ontology Demo · Cuadro de Mando de Dirección\n"], 0, 0, 12, 1),
    text("subtitulo", ["KPIs **oficiales** calculados sobre las metric views certificadas de Unity Catalog. ",
                       "Ejercicio = año natural. Excluye cuentas internas (TST-) y, en ARPU y churn, las líneas M2M/IoT."], 0, 1, 12, 1),
    counter("kpi-arpu", "ARPU 2025 (€/línea/mes)", "arpu", EUR, 0, 2),
    counter("kpi-churn", "Churn voluntario mensual 2025", "churn", PCT2, 3, 2),
    counter("kpi-nps", "NPS 2025", "nps", NUM1, 6, 2),
    counter("kpi-disp", "Disponibilidad de red 2025", "disponibilidad", PCT4, 9, 2),
    chart("arpu-mes", "line", "ARPU mensual oficial", "ds_ingresos_mes", "mes", [("arpu", "ARPU (€)", EUR)], 0, 5,
          desc="Ingresos de servicio (sin terminales, altas ni penalizaciones) / líneas facturadas. Sin M2M/IoT ni cuentas internas."),
    chart("ingresos-mes", "bar", "Ingresos de servicio vs venta de terminales", "ds_ingresos_mes", "mes",
          [("ingresos_servicio", "Ingresos de servicio", EUR_M), ("venta_terminales", "Venta de terminales", EUR_M)], 6, 5,
          desc="La venta de terminales NO es ingreso de servicio y no entra en el ARPU."),
    chart("churn-mes", "line", "Churn voluntario mensual", "ds_churn_mes", "mes", [("churn", "Churn", PCT2)], 0, 10,
          desc="Bajas voluntarias (portabilidad saliente + baja voluntaria) / parque a inicio de mes. El impago NO es churn."),
    chart("nps-canal", "bar", "NPS por canal de encuesta (2025)", "ds_nps_canal", "canal", [("nps", "NPS", NUM1)], 6, 10, xtype="categorical",
          desc="NPS = % promotores (9-10) − % detractores (0-6). No es la puntuación media."),
    table("aportacion", "Aportación al Fondo Audiovisual por ejercicio (tipos de planificación de Finanzas)", "ds_aportacion",
          [("anio", "Ejercicio", None), ("ingresos_servicio", "Base: ingresos de servicio", EUR),
           ("tipo_planificacion_audiovisual", "Tipo de planificación", PCT2), ("aportacion_fondo_audiovisual", "Aportación (€)", EUR)], 0, 15),
    chart("red-mes", "line", "Disponibilidad de red mensual", "ds_red_mes", "mes", [("disponibilidad", "Disponibilidad", PCT4)], 6, 15,
          desc="1 − minutos de corte total NO programado / minutos-celda. El mantenimiento programado no penaliza."),
    text("glosario", ["## Glosario de KPIs (fuente: Finanzas, Comercial y Operaciones de Red)\n", "\n",
                      "- **Ejercicio**: año natural (enero-diciembre). Trimestres en formato de resultados: 1T25, 2T25...\n",
                      "- **Tipos de planificación del Fondo Audiovisual**: 2024 = 0,90 %, 2025 = 1,20 %, 2026 = 1,50 %. La tabla ref_tasas_regulatorias solo guarda el vigente (1,50 %).\n",
                      "- **Churn oficial**: solo bajas voluntarias. IMPAGO, MIGRACION_PREPAGO_POSTPAGO y CAMBIO_TITULAR no son churn.\n",
                      "- **Fuente de facturación**: finanzas.fact_facturacion_mensual (sin IVA). La tabla legacy.facturacion_sap_bw está deprecada.\n"], 0, 20, 12, 3),
]

dashboard = {
    "datasets": [{"name": k, "displayName": k.replace("ds_", "").replace("_", " ").title(),
                  "queryLines": [l + "\n" for l in v.splitlines()]} for k, v in DATASETS.items()],
    "pages": [{"name": "direccion", "displayName": "Dirección", "pageType": "PAGE_TYPE_CANVAS", "layoutVersion": "GRID_V1", "layout": layout}],
    "uiSettings": {"theme": {
        "canvasBackgroundColor": {"light": "#F7F9FC", "dark": "#1F272D"},
        "widgetBackgroundColor": {"light": "#FFFFFF", "dark": "#11171C"},
        "fontColor": {"light": "#0B2545", "dark": "#E8ECF0"},
        "selectionColor": {"light": "#2272B4", "dark": "#8ACAFF"},
        "visualizationColors": ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00", "#F0E442"],
        "widgetHeaderAlignment": "LEFT"}},
}

if __name__ == "__main__":
    os.makedirs("dashboard", exist_ok=True)
    json.dump(dashboard, open("dashboard/dashboard.json", "w"), ensure_ascii=False, indent=1)
    # también vuelca las queries con catálogo para probarlas
    with open("/tmp/dash_queries.sql", "w") as f:
        for k, v in DATASETS.items():
            q = v.replace("finanzas.", "ontology_demo.finanzas.").replace("clientes.", "ontology_demo.clientes.").replace("red.", "ontology_demo.red.")
            f.write(q + ";\n")
    print("ok")
