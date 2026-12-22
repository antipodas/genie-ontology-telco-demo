#!/usr/bin/env python3
"""
CONOCIMIENTO MODELADO · Gobierno semántico de Viewo Telecom (idempotente)

  1. Governed tags + Domains / Subdomains   (Discover → Domains)
  2. Asignar catálogo y esquemas a dominios   (SET TAG ...)
  3. Certificar / deprecar activos          (system.certification_status)
  4. Pages: definiciones de negocio         (Discover → Pages)

Uso:
  python3 scripts/setup_gobierno.py --profile <perfil> [--page-tasas]

  --page-tasas  crea también la Page de "tipos de planificación" (por defecto NO,
                para que en la demo ese conocimiento venga SOLO del notebook = learned).
"""
import argparse
import sys

from databricks.sdk import WorkspaceClient

ROOT = "Unity Ontology Demo"
SUBDOMINIOS = {
    "Finanzas": ("Facturación, ingresos, ARPU, calendario de reporting y tasas regulatorias",
                 "Dominio Finanzas de Viewo Telecom (Dirección Financiera). Activos: finanzas.fact_facturacion_mensual, "
                 "finanzas.mv_ingresos (ARPU e ingresos de servicio certificados), finanzas.dim_calendario (ejercicio = año natural, trimestres 1T-4T), "
                 "finanzas.ref_tasas_regulatorias. El esquema legacy (SAP BW) está deprecado."),
    "Clientes": ("Parque, altas, bajas, churn y NPS",
                 "Dominio Clientes de Viewo Telecom (Dirección Comercial). Activos: clientes.fact_parque_mensual, "
                 "clientes.mv_churn (churn voluntario certificado), clientes.mv_nps (NPS certificado), dim_cliente, dim_linea, dim_tarifa."),
    "Red": ("Disponibilidad de red e incidencias",
            "Dominio Red de Viewo Telecom (Operaciones de Red / NOC). Activos: red.mv_disponibilidad_red (certificada), "
            "red.fact_incidencias_red, red.dim_celda, red.agg_disponibilidad_diaria."),
}
SCHEMA_DOMINIO = {"finanzas": "Finanzas", "legacy": "Finanzas", "clientes": "Clientes", "red": "Red", "referencia": None}

CERTIFICADOS = [
    "ontology_demo.finanzas.mv_ingresos", "ontology_demo.finanzas.fact_facturacion_mensual", "ontology_demo.finanzas.dim_calendario",
    "ontology_demo.clientes.mv_churn", "ontology_demo.clientes.mv_nps", "ontology_demo.clientes.fact_parque_mensual",
    "ontology_demo.clientes.dim_cliente", "ontology_demo.clientes.dim_linea",
    "ontology_demo.red.mv_disponibilidad_red", "ontology_demo.red.agg_disponibilidad_diaria",
]
DEPRECADOS = ["ontology_demo.legacy.facturacion_sap_bw"]

PAGES = [
    ("Finanzas", "ARPU (Unity Ontology Demo)", ["ARPU", "ingreso medio por línea", "average revenue per user", "ARPL"],
     "ARPU oficial de Viewo Telecom: ingresos de servicio / líneas facturadas al mes, sin M2M/IoT ni cuentas internas.",
     """### Definición
**ARPU = ingresos de servicio / líneas facturadas en el mes** (euros por línea y mes, sin IVA).

- **Ingresos de servicio** = CUOTA_SERVICIO + CONSUMO_ADICIONAL + ROAMING. **No** incluye VENTA_TERMINAL, CUOTA_ALTA ni PENALIZACION_PERMANENCIA.
- Se excluyen las líneas **M2M/IoT** y las **cuentas internas** (segmento Interno, cliente_id TST-).
- Para un año o trimestre: media ponderada (ingresos de servicio del periodo / líneas-mes del periodo).

### Fuente certificada
`ontology_demo.finanzas.mv_ingresos` → ``MEASURE(`ARPU`)``

### Valores de referencia
2024 = 28,62 € · 2025 = 29,59 €

**Owner:** Dirección Financiera · Control de Gestión"""),
    ("Finanzas", "Calendario de reporting (Unity Ontology Demo)", ["ejercicio", "año fiscal", "FY", "1T25", "trimestre", "9M"],
     "El ejercicio de Viewo Telecom es el año natural; los trimestres se reportan como 1T25, 2T25, 3T25, 4T25.",
     """### Definición
El **ejercicio** de Viewo Telecom coincide con el **año natural** (1 de enero → 31 de diciembre).

| Etiqueta | Periodo |
|---|---|
| 1T25 | enero-marzo 2025 |
| 2T25 | abril-junio 2025 |
| 3T25 | julio-septiembre 2025 |
| 4T25 | octubre-diciembre 2025 |
| 9M25 / enero-septiembre | acumulado 1T25 + 2T25 + 3T25 |

### Fuente certificada
`ontology_demo.finanzas.dim_calendario` (columnas `anio`, `trimestre`, `trimestre_reporting`). En las metric views: dimensiones `Año`, `Trimestre` y `Trimestre reporting`."""),
    ("Finanzas", "Fuente oficial de facturación (Unity Ontology Demo)", ["facturación", "ingresos", "revenue", "SAP BW"],
     "La facturación oficial es finanzas.fact_facturacion_mensual (sin IVA). legacy.facturacion_sap_bw está deprecada.",
     """### Qué tabla usar
- ✅ **Oficial:** `ontology_demo.finanzas.fact_facturacion_mensual` (importes **sin IVA**) y la metric view `ontology_demo.finanzas.mv_ingresos`.
- ❌ **Deprecada:** `ontology_demo.legacy.facturacion_sap_bw` → importes **con IVA (21 %)** y marzo 2025 cargado **dos veces**. No usar para reporting."""),
    ("Clientes", "Churn (Unity Ontology Demo)", ["churn", "tasa de fuga", "tasa de abandono", "bajas", "churn rate"],
     "Churn oficial de Viewo Telecom = bajas voluntarias / parque a inicio de mes. Impago, migraciones y cambios de titular NO son churn.",
     """### Definición
**Tasa de churn mensual = bajas voluntarias del mes / parque a inicio de mes.**

| motivo_baja | ¿Es churn? |
|---|---|
| PORTABILIDAD_SALIENTE | ✅ Sí |
| BAJA_VOLUNTARIA | ✅ Sí |
| IMPAGO | ❌ No (churn involuntario, se reporta aparte) |
| MIGRACION_PREPAGO_POSTPAGO | ❌ No (el cliente se queda) |
| CAMBIO_TITULAR | ❌ No |

- Perímetro: excluye líneas **M2M/IoT** y **cuentas internas**.
- Periodo de varios meses: bajas voluntarias / suma de parques a inicio de cada mes.

### Fuente certificada
`ontology_demo.clientes.mv_churn` → ``MEASURE(`Tasa de churn`)``

Referencias: 2024 = 0,59 % · 2025 = 0,65 % mensual.

**Owner:** Dirección Comercial · Customer Intelligence"""),
    ("Clientes", "NPS (Unity Ontology Demo)", ["NPS", "net promoter score", "recomendación"],
     "NPS de Viewo Telecom = % promotores (9-10) − % detractores (0-6). No es la media de la puntuación.",
     """### Definición
**NPS = % promotores (9-10) − % detractores (0-6)**, escala −100 a +100. **No** es la puntuación media.

Excluye encuestas de cuentas internas (TST-).

### Fuente certificada
`ontology_demo.clientes.mv_nps` → ``MEASURE(`NPS`)``"""),
    ("Clientes", "Cuentas internas y de prueba (Unity Ontology Demo)", ["TST", "cuentas de prueba", "líneas internas", "segmento Interno"],
     "Clientes con segmento Interno (cliente_id TST-) son empleados/laboratorio: se excluyen de todos los KPIs.",
     """Los clientes con `segmento = 'Interno'` (su `cliente_id` empieza por **TST-**) son líneas de empleados, laboratorio y pruebas de red.
**Se excluyen de TODOS los KPIs** (ingresos, ARPU, parque, churn, NPS). Las metric views certificadas ya aplican este filtro."""),
    ("Red", "Disponibilidad de red (Unity Ontology Demo)", ["disponibilidad", "uptime", "availability", "SLA de red"],
     "Disponibilidad = 1 − minutos de corte total NO programado / minutos-celda. Mantenimiento programado no penaliza.",
     """### Definición
**Disponibilidad = 1 − (minutos de CORTE_TOTAL no programado) / (minutos-celda disponibles).**
- Mantenimiento programado y degradaciones **no** penalizan.
- Objetivo SLA ≥ 99,98 %.

### Fuente certificada
`ontology_demo.red.mv_disponibilidad_red` → ``MEASURE(`Disponibilidad de red`)``"""),
    ("Red", "Incidencia crítica (Unity Ontology Demo)", ["incidencia crítica", "incidente grave", "crisis de red"],
     "Incidencia crítica = no programada y (≥ 1.000 clientes afectados o > 4 horas).",
     """Una incidencia de `ontology_demo.red.fact_incidencias_red` es **crítica** si **NO es mantenimiento programado** y además:
- `clientes_afectados >= 1000`, **o**
- `duracion_min > 240` (más de 4 horas).

Se escalan al Comité de Crisis y se reportan a la CNMC."""),
]

PAGE_TASAS = ("Finanzas", "Tipos de planificación de tasas regulatorias (Unity Ontology Demo)",
              ["planning rates", "tipos de planificación", "Fondo Audiovisual", "tasa audiovisual", "CNMC"],
              "Tipos de planificación por ejercicio: Fondo Audiovisual 0,90 % (2024), 1,20 % (2025), 1,50 % (2026).",
              """| Tasa | 2024 | 2025 | 2026 |
|---|---|---|---|
| Aportación al Fondo Audiovisual | 0,90 % | 1,20 % | 1,50 % |
| Tasa general de operadores CNMC | 0,08 % | 0,10 % | 0,10 % |

Base: ingresos de servicio (sin terminales, sin IVA). `ref_tasas_regulatorias` solo guarda el valor vigente.""")


def sql(w, wh, stmt):
    r = w.statement_execution.execute_statement(statement=stmt, warehouse_id=wh, wait_timeout="50s")
    ok = r.status.state.value == "SUCCEEDED"
    print(("  ✓ " if ok else "  ✗ ") + stmt[:110] + ("" if ok else f"  -> {r.status.error.message[:200]}"))
    return ok


ICONOS = {ROOT: ("STRATEGY", "#0066FF"), "Finanzas": ("COINS", "#00A389"), "Clientes": ("USERS_THREE", "#8A63D2"), "Red": ("PLUGS_CONNECTED", "#E5862E")}
LIMITE_DOMINIOS = 300   # límite por cuenta observado; la cuenta entera comparte el cupo


def ensure_domain(w, tag_key, subtitle, description, parent_id=None, owner_ids=None):
    """Crea o actualiza un dominio publicado, con icono y responsables, listo para Ontology Manager."""
    existing = {d["tag_key"]: d for d in list_domains(w)}
    icon_name, color = ICONOS.get(tag_key.split("/")[-1], ICONOS[ROOT])
    body = {"tag_key": tag_key, "display_name": tag_key.split("/")[-1] if parent_id else tag_key,
            "subtitle": subtitle, "description": description, "icon": {"name": icon_name, "color": color}}
    if owner_ids:
        body["business_owner_ids"] = owner_ids
        body["technical_owner_ids"] = owner_ids
    if parent_id:
        body["parent_domain_id"] = parent_id
    if tag_key in existing:
        d = existing[tag_key]
        mask = "display_name,subtitle,description,icon" + (",business_owner_ids,technical_owner_ids" if owner_ids else "")
        d = w.api_client.do("PATCH", f"/api/2.0/domains/{d['domain_id']}", query={"update_mask": mask}, body=body)
        print(f"  = dominio actualizado: {tag_key}")
    else:
        try:
            w.api_client.do("POST", "/api/2.1/tag-policies", body={"tag_key": tag_key, "description": description[:500]})
        except Exception as e:  # ya existe
            if "ALREADY_EXISTS" not in str(e) and "already exists" not in str(e).lower():
                print("  aviso tag policy:", e)
        d = w.api_client.do("POST", "/api/2.0/domains", body=body)
        print(f"  + dominio creado: {tag_key} ({d['domain_id']})")
    if d.get("effective_draft"):
        publish_domain(w, d)
    return d["domain_id"]


def publish_domain(w, d):
    """Los dominios nuevos pueden quedar en borrador (solo los ven los responsables) hasta publicarlos."""
    error = ""
    for field in ("draft", "effective_draft"):
        try:
            r = w.api_client.do("PATCH", f"/api/2.0/domains/{d['domain_id']}", query={"update_mask": field}, body={field: False})
            if not r.get("effective_draft"):
                print(f"    publicado: {d['tag_key']}")
                return
        except Exception as e:
            error = str(e)[:120]
    print(f"    aviso: {d['tag_key']} sigue en borrador; publícalo en Discover → Ontology. {error}")


def domain_capacity(w, needed):
    """Evita que el SDK se quede reintentando si la cuenta ya está en el límite de dominios."""
    doms = list_domains(w)
    mine = [d for d in doms if d["tag_key"] == ROOT or d["tag_key"].startswith(ROOT + "/")]
    free = LIMITE_DOMINIOS - len(doms)
    missing = needed - len(mine)
    print(f"  dominios en la cuenta: {len(doms)} de {LIMITE_DOMINIOS} · de esta demo: {len(mine)} · faltan por crear: {max(missing, 0)}")
    return missing <= free


def list_domains(w):
    out, token = [], None
    while True:
        r = w.api_client.do("GET", "/api/2.0/domains", query={"page_token": token} if token else None)
        out += r.get("domains", [])
        token = r.get("next_page_token")
        if not token:
            return out


def ensure_page(w, domain_id, title, synonyms, description, body):
    pages, token = [], None
    while True:
        r = w.api_client.do("GET", "/api/2.0/knowledge/pages", query={"page_token": token} if token else None)
        pages += r.get("pages", [])
        token = r.get("next_page_token")
        if not token:
            break
    payload = {"display_name": title, "domain": f"domains/{domain_id}", "description": description,
               "synonyms": synonyms, "body": body, "state": "PUBLISHED"}
    for p in pages:
        if p.get("display_name") == title:
            pid = p["name"].split("/")[1]
            w.api_client.do("PATCH", f"/api/2.0/knowledge/pages/{pid}",
                            query={"update_mask": "description,synonyms,body,state"}, body=payload)
            print(f"  = page actualizada: {title}")
            return
    r = w.api_client.do("POST", "/api/2.0/knowledge/pages", body=payload)
    print(f"  + page creada: {title} ({r.get('name')})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", required=True)
    ap.add_argument("--warehouse-id")
    ap.add_argument("--page-tasas", action="store_true")
    ap.add_argument("--skip-domains", action="store_true",
                    help="Omite dominios y Pages (objetos de cuenta). El script ya los omite solo si la cuenta no tiene sitio.")
    a = ap.parse_args()
    w = WorkspaceClient(profile=a.profile)
    wh = a.warehouse_id or [x for x in w.warehouses.list()][0].id

    if a.skip_domains:
        print("1, 2, 4) Dominios y Pages omitidos (--skip-domains)")
    elif not domain_capacity(w, 1 + len(SUBDOMINIOS)):
        print("1, 2, 4) La cuenta no tiene sitio para los dominios de la demo (límite de 300 por cuenta).\n"
              "         Se omiten dominios y Pages: Ontology Manager mostrará los activos pero no los dominios.\n"
              "         Borra dominios que no uses y vuelve a lanzar este script.")
    else:
        governance_domains(w, wh, a.page_tasas)
    print("3) Certificar / deprecar")
    for t in CERTIFICADOS:
        sql(w, wh, f"SET TAG ON TABLE {t} `system.certification_status` = `certified`")
    for t in DEPRECADOS:
        sql(w, wh, f"SET TAG ON TABLE {t} `system.certification_status` = `deprecated`")
        sql(w, wh, f"COMMENT ON TABLE {t} IS 'DEPRECADA. Extracción heredada de SAP BW: importes CON IVA y marzo-2025 duplicado. Usar ontology_demo.finanzas.fact_facturacion_mensual.'")
    print("Listo.")


def governance_domains(w, wh, page_tasas):
    print("1) Dominios")
    owners = [int(w.current_user.me().id)]
    root_id = ensure_domain(w, ROOT, "Demo Unity Ontology · datos sintéticos",
                            "Dominio raíz de Viewo Telecom. Subdominios: Finanzas, Clientes y Red.", owner_ids=owners)
    sub_ids = {}
    for name, (subtitle, desc) in SUBDOMINIOS.items():
        sub_ids[name] = ensure_domain(w, f"{ROOT}/{name}", subtitle, desc, parent_id=root_id, owner_ids=owners)

    print("2) Asignar activos a dominios (tags en catálogo y esquemas; las tablas heredan)")
    sql(w, wh, f"SET TAG ON CATALOG ontology_demo `{ROOT}`")
    for schema, dom in SCHEMA_DOMINIO.items():
        if dom:
            sql(w, wh, f"SET TAG ON SCHEMA ontology_demo.{schema} `{ROOT}/{dom}`")

    print("4) Pages (definiciones de negocio)")
    pages = PAGES + ([PAGE_TASAS] if page_tasas else [])
    for dom, title, syn, desc, body in pages:
        ensure_page(w, sub_ids[dom], title, syn, desc, body)


if __name__ == "__main__":
    sys.exit(main())
