#!/usr/bin/env python3
"""
Runs one or more .sql files against a Databricks SQL Warehouse.

Usage:
    python3 scripts/run_sql.py --profile <profile> sql/01_schemas.sql sql/02_synthetic_data.sql

- Splits statements on ';' at the end of a line (do not use ';' inside strings).
- Uses the warehouse given with --warehouse-id, or the first available one (serverless preferred).
"""
import argparse
import re
import sys
import time

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import StatementState


def pick_warehouse(w: WorkspaceClient) -> str:
    whs = list(w.warehouses.list())
    if not whs:
        sys.exit("No SQL warehouses in the workspace")
    whs.sort(key=lambda x: (not bool(x.enable_serverless_compute), x.name))
    return whs[0].id


def split_statements(sql_text: str):
    # removes full-line comments and splits on ';' at the end of a line
    lines = [l for l in sql_text.splitlines() if not l.strip().startswith("--")]
    text = "\n".join(lines)
    parts = re.split(r";\s*\n", text + "\n")
    return [p.strip().rstrip(";") for p in parts if p.strip()]


def run(w, wh, stmt, label):
    t0 = time.time()
    r = w.statement_execution.execute_statement(statement=stmt, warehouse_id=wh, wait_timeout="50s")
    while r.status.state in (StatementState.PENDING, StatementState.RUNNING):
        time.sleep(3)
        r = w.statement_execution.get_statement(r.statement_id)
    if r.status.state != StatementState.SUCCEEDED:
        print(f"  ✗ {label}\n{stmt[:400]}\n  ERROR: {r.status.error.message if r.status.error else r.status.state}")
        sys.exit(1)
    rows = r.result.data_array if r.result and r.result.data_array else []
    print(f"  ✓ {label} ({time.time()-t0:.1f}s){' → ' + str(rows[:5]) if rows and len(rows) <= 20 else ''}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", required=True)
    ap.add_argument("--warehouse-id")
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    w = WorkspaceClient(profile=a.profile)
    wh = a.warehouse_id or pick_warehouse(w)
    print(f"Warehouse: {wh}")
    for f in a.files:
        print(f"▶ {f}")
        stmts = split_statements(open(f, encoding="utf-8").read())
        for i, s in enumerate(stmts, 1):
            first = re.sub(r"\s+", " ", s)[:90]
            run(w, wh, s, f"[{i}/{len(stmts)}] {first}")


if __name__ == "__main__":
    main()
