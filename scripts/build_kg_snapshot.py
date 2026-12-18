#!/usr/bin/env python3
"""
Instantánea del KNOWLEDGE GRAPH DE INSTANCIAS para la vista "Grafo de instancias"
de la app "Genie Ontology Demo · Ontology Explorer".

Lee de ontology_demo.grafo (sql/05_grafo_conocimiento.sql):
  - las incidencias CRÍTICAS de 2025 con más impacto (regla de la Ontology),
  - y, para cada una, su vecindario en el grafo:
      (Incidencia)-[AFECTA_A]->(Celda)-[UBICADA_EN]->(Provincia)
      (Celda)<-[SERVIDA_POR]-(Linea)<-[TITULAR_DE]-(Cliente)
      (Linea)-[CONTRATA]->(Tarifa)
      otras incidencias de 2025 sobre la misma celda (recurrencia).

Uso:    python3 scripts/build_kg_snapshot.py --profile <perfil> [--n 6]
Salida: app/genie-ontology-explorer/client/public/kg.json
"""
import argparse
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from anonymize_snapshot import anonymize  # noqa: E402
import os
import time

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import StatementState

OUT = "app/genie-ontology-explorer/client/public/kg.json"

CYPHER = """MATCH (i:Incidencia {nodo_id: $id})-[:AFECTA_A]->(c:Celda)
      <-[:SERVIDA_POR]-(l:Linea)<-[:TITULAR_DE]-(cl:Cliente)
RETURN cl.nodo_id, cl.segmento, count(l) AS lineas"""

SQL_TEMPLATE = "SELECT * FROM ontology_demo.grafo.impacto_incidencia('{id}')\nORDER BY ingresos_servicio_mes_eur DESC"


def sql(w, wh, q):
    r = w.statement_execution.execute_statement(statement=q, warehouse_id=wh, wait_timeout="50s")
    while r.status.state in (StatementState.PENDING, StatementState.RUNNING):
        time.sleep(2)
        r = w.statement_execution.get_statement(r.statement_id)
    if r.status.state != StatementState.SUCCEEDED:
        raise RuntimeError(f"{q[:120]} -> {r.status.error.message if r.status.error else r.status.state}")
    cols = [c.name for c in r.manifest.schema.columns]
    return [dict(zip(cols, row)) for row in (r.result.data_array or [])]


def lit(xs):
    return ", ".join("'" + x.replace("'", "''") + "'" for x in xs) or "''"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", required=True)
    ap.add_argument("--warehouse-id")
    ap.add_argument("--n", type=int, default=6, help="número de incidencias críticas a incluir")
    a = ap.parse_args()
    w = WorkspaceClient(profile=a.profile)
    wh = a.warehouse_id or [x for x in w.warehouses.list()][0].id
    host = w.config.host.rstrip("/")

    # Incidencias críticas 2025 con más clientes Gran Empresa; una por provincia para variar
    top = sql(w, wh, f"""
        SELECT * FROM (
          SELECT v.*, row_number() OVER (PARTITION BY provincia ORDER BY clientes_gran_empresa DESC, ingresos_servicio_mes_eur DESC) rp
          FROM ontology_demo.grafo.v_impacto_incidencias_criticas v
          WHERE year(fecha_hora_inicio) = 2025)
        WHERE rp = 1
        ORDER BY clientes_gran_empresa DESC, clientes_afectados DESC
        LIMIT {a.n}""")

    totals = sql(w, wh, """
        SELECT count(*) AS incidencias, sum(clientes_gran_empresa) AS clientes_ge,
               round(sum(ingresos_servicio_mes_eur), 2) AS ingresos
        FROM ontology_demo.grafo.v_impacto_incidencias_criticas WHERE year(fecha_hora_inicio) = 2025""")[0]
    sizes = sql(w, wh, """
        SELECT 'nodos' AS k, count(*) AS n FROM ontology_demo.grafo.nodos
        UNION ALL SELECT 'aristas', count(*) FROM ontology_demo.grafo.aristas""")

    incidents = []
    for t in top:
        iid, cel = t["incidencia_id"], t["celda_id"]
        nodes, edges = {}, []

        def add(nid, tipo, label, props=None):
            nodes.setdefault(nid, {"id": nid, "tipo": tipo, "label": label, "props": props or {}})

        add(f"inc:{iid}", "Incidencia", iid, {
            "inicio": t["fecha_hora_inicio"][:16].replace("T", " "), "duracion_min": t["duracion_min"],
            "clientes_afectados_red": t["clientes_afectados"], "causa": t["causa"], "tipo_incidencia": t["tipo_incidencia"],
            "critica": "sí (regla de la Ontology)"})
        add(f"cel:{cel}", "Celda", cel, {"tecnologia": t["tecnologia"], "provincia": t["provincia"]})
        add(f"prov:{t['provincia']}", "Provincia", t["provincia"])
        edges += [{"s": f"inc:{iid}", "t": f"cel:{cel}", "r": "AFECTA_A"},
                  {"s": f"cel:{cel}", "t": f"prov:{t['provincia']}", "r": "UBICADA_EN"}]

        rows = sql(w, wh, f"""
            SELECT s.linea_id, l.tipo_linea, l.estado_linea, l.cliente_id, d.segmento, tar.tarifa_id, tar.nombre_tarifa,
                   tar.cuota_mensual_eur
            FROM ontology_demo.grafo.linea_celda_servicio s
            JOIN ontology_demo.clientes.dim_linea l USING (linea_id)
            JOIN ontology_demo.clientes.dim_cliente d USING (cliente_id)
            JOIN ontology_demo.clientes.dim_tarifa tar ON tar.tarifa_id = l.tarifa_id
            WHERE s.celda_id = '{cel}'""")
        for r in rows:
            lin, cli, tar = f"lin:{r['linea_id']}", f"cli:{r['cliente_id']}", f"tar:{r['tarifa_id']}"
            add(lin, "Linea", r["linea_id"], {"tipo_linea": r["tipo_linea"], "estado": r["estado_linea"]})
            add(cli, "Cliente", r["cliente_id"], {"segmento": r["segmento"]})
            add(tar, "Tarifa", r["nombre_tarifa"], {"cuota_mensual_eur": r["cuota_mensual_eur"]})
            edges += [{"s": lin, "t": f"cel:{cel}", "r": "SERVIDA_POR"},
                      {"s": cli, "t": lin, "r": "TITULAR_DE"},
                      {"s": lin, "t": tar, "r": "CONTRATA"}]

        others = sql(w, wh, f"""
            SELECT incidencia_id, fecha_hora_inicio, duracion_min, clientes_afectados, causa, tipo_incidencia,
                   (NOT es_mantenimiento_programado AND (clientes_afectados >= 1000 OR duracion_min > 240)) AS critica
            FROM ontology_demo.red.fact_incidencias_red
            WHERE celda_id = '{cel}' AND year(fecha_hora_inicio) = 2025 AND incidencia_id <> '{iid}'
            ORDER BY fecha_hora_inicio LIMIT 6""")
        for o in others:
            oid = f"inc:{o['incidencia_id']}"
            add(oid, "Incidencia", o["incidencia_id"], {
                "inicio": o["fecha_hora_inicio"][:16].replace("T", " "), "duracion_min": o["duracion_min"],
                "clientes_afectados_red": o["clientes_afectados"], "causa": o["causa"], "tipo_incidencia": o["tipo_incidencia"],
                "critica": "sí (regla de la Ontology)" if o["critica"] == "true" else "no", "secundaria": "true"})
            edges.append({"s": oid, "t": f"cel:{cel}", "r": "AFECTA_A"})

        n_rec = int(sql(w, wh, f"SELECT count(*) AS n FROM ontology_demo.red.fact_incidencias_red WHERE celda_id = '{cel}' AND year(fecha_hora_inicio) = 2025")[0]["n"])
        impacto = sql(w, wh, SQL_TEMPLATE.format(id=iid))
        incidents.append({
            "id": iid, "provincia": t["provincia"], "tecnologia": t["tecnologia"], "celda": cel,
            "inicio": t["fecha_hora_inicio"][:16].replace("T", " "), "duracion_min": int(t["duracion_min"]),
            "clientes_afectados_red": int(t["clientes_afectados"]), "causa": t["causa"],
            "lineas": int(t["lineas_identificadas"]), "clientes": int(t["clientes_identificados"]),
            "gran_empresa": int(t["clientes_gran_empresa"]), "ingresos": float(t["ingresos_servicio_mes_eur"]),
            "recurrencia_2025": n_rec,
            "impacto": [{"cliente_id": r["cliente_id"], "segmento": r["segmento"], "lineas": int(r["lineas_afectadas"]),
                         "ingresos": float(r["ingresos_servicio_mes_eur"])} for r in impacto],
            "sql": SQL_TEMPLATE.format(id=iid), "cypher": CYPHER.replace("$id", f"'inc:{iid}'"),
            "nodes": list(nodes.values()), "edges": edges,
        })
        print(f"  {iid} {t['provincia']}: {len(nodes)} nodos, {len(edges)} aristas, {t['clientes_gran_empresa']} Gran Empresa")

    out = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "workspace": host,
        "schema": "ontology_demo.grafo",
        "size": {r["k"]: int(r["n"]) for r in sizes},
        "totals_2025": {"incidencias_criticas": int(totals["incidencias"]), "clientes_gran_empresa": int(totals["clientes_ge"] or 0),
                        "ingresos_servicio_mes_eur": float(totals["ingresos"] or 0)},
        "rule": {"page": "Incidencia crítica (Genie Ontology Demo)",
                 "text": "No programada y (≥ 1.000 clientes afectados o duración > 4 h)"},
        "links": {"schema": f"{host}/explore/data/ontology_demo/grafo",
                  "function": f"{host}/explore/data/functions/ontology_demo/grafo/impacto_incidencia"},
        "incidents": incidents,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    # Never commit workspace ids or hosts: see scripts/anonymize_snapshot.py.
    out = anonymize(out, host)
    json.dump(out, open(OUT, "w"), ensure_ascii=False, indent=1)
    print(f"OK {OUT}: {len(incidents)} incidencias")


if __name__ == "__main__":
    main()
