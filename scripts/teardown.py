"""Find and delete everything this demo created, by name (no local state needed).

    python3 scripts/teardown.py --profile <profile> --dry-run    # read only: what still exists, what bills while idle
    python3 scripts/teardown.py --profile <profile> --stop-only  # stop the app (the only idle biller), keep the rest
    python3 scripts/teardown.py --profile <profile>              # delete everything (asks you to type DELETE)
    python3 scripts/teardown.py --profile <profile> --yes        # same, without asking

Only objects whose names start with "Unity Ontology Demo" (plus the ontology_demo catalog and the
ontology-explorer app) are touched. The SQL warehouse is never deleted: the demo reuses yours.
"""
import argparse
import sys

from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import NotFound, ResourceDoesNotExist

ROOT = "Unity Ontology Demo"
CATALOG = "ontology_demo"
APP = "ontology-explorer"
FOLDER = f"/Workspace/Shared/{ROOT}"
TAG_POLICIES = [f"{ROOT}/Finance", f"{ROOT}/Customers", f"{ROOT}/Network", ROOT]


def paged(w, path, key):
    out, tok = [], None
    while True:
        r = w.api_client.do("GET", path, query={"page_token": tok} if tok else None) or {}
        out += r.get(key, [])
        tok = r.get("next_page_token")
        if not tok:
            return out


def exists(fn):
    try:
        fn()
        return True
    except (NotFound, ResourceDoesNotExist):
        return False
    except Exception as e:  # noqa: BLE001 (an API that is not enabled counts as "not there")
        if "does not exist" in str(e).lower() or "not found" in str(e).lower():
            return False
        raise


def inventory(w):
    """Returns [(kind, name, idle_biller, delete_fn)] in safe deletion order."""
    items = []
    try:
        app = w.apps.get(APP)
        state = app.compute_status.state.value if app.compute_status and app.compute_status.state else "?"
        items.append(("app", f"{APP} (compute {state})", state not in ("STOPPED", "DELETING"),
                      lambda: w.apps.delete(APP)))
    except (NotFound, ResourceDoesNotExist):
        pass
    agents = {}  # the same agent can show up in the legacy spaces list and in the agents list
    for s in paged(w, "/api/2.0/genie/spaces", "spaces"):
        agents[s["space_id"]] = s.get("title") or ""
    for g in paged(w, "/api/2.0/genie/agents", "agents"):
        agents[g["name"].split("/", 1)[1]] = g.get("display_name") or ""
    for sid, title in agents.items():
        if title.startswith(ROOT):
            items.append(("genie agent", title, False,
                          lambda sid=sid: w.api_client.do("DELETE", f"/api/2.0/genie/spaces/{sid}")))
    for d in w.lakeview.list():
        if (d.display_name or "").startswith(ROOT) and str(d.lifecycle_state) != "LifecycleState.TRASHED":
            items.append(("dashboard", d.display_name, False, lambda i=d.dashboard_id: w.lakeview.trash(i)))
    for q in w.queries.list():
        if (q.display_name or "").startswith(ROOT):
            items.append(("query", q.display_name, False, lambda i=q.id: w.queries.delete(i)))
    for p in paged(w, "/api/2.0/knowledge/pages", "pages"):
        if f"({ROOT})" in p.get("display_name", ""):
            pid = p["name"].split("/")[1]
            items.append(("page", p["display_name"], False,
                          lambda pid=pid: w.api_client.do("DELETE", f"/api/2.0/knowledge/pages/{pid}")))
    doms = [d for d in paged(w, "/api/2.0/domains", "domains")
            if d["tag_key"] == ROOT or d["tag_key"].startswith(ROOT + "/")]
    for d in sorted(doms, key=lambda d: -d["tag_key"].count("/")):  # subdomains first
        items.append(("domain", d["tag_key"], False,
                      lambda i=d["domain_id"]: w.api_client.do("DELETE", f"/api/2.0/domains/{i}")))
    if exists(lambda: w.catalogs.get(CATALOG)):
        items.append(("catalog", f"{CATALOG} (all schemas, tables, views, metric views)", False,
                      lambda: w.catalogs.delete(CATALOG, force=True)))
    for t in TAG_POLICIES:
        if exists(lambda t=t: w.api_client.do("GET", f"/api/2.1/tag-policies/{t}")):
            items.append(("tag policy", t, False,
                          lambda t=t: w.api_client.do("DELETE", f"/api/2.1/tag-policies/{t}")))
    if exists(lambda: w.workspace.get_status(FOLDER)):
        items.append(("folder", f"{FOLDER} (notebooks)", False, lambda: w.workspace.delete(FOLDER, recursive=True)))
    return items


def show(items):
    if not items:
        print("Nothing from the demo is left in this workspace. Nothing here bills.")
        return
    for kind, name, idle, _ in items:
        print(f"  {kind:<12} {name}{'   <- bills while idle' if idle else ''}")
    n = sum(1 for i in items if i[2])
    print(f"{len(items)} objects found, {n} billing while idle."
          + ("" if n else " Storage of the catalog tables is the only remaining cost (cents)."))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", required=True)
    ap.add_argument("--dry-run", action="store_true", help="list only, change nothing")
    ap.add_argument("--stop-only", action="store_true", help="stop the app, delete nothing")
    ap.add_argument("--yes", action="store_true", help="do not ask for confirmation")
    a = ap.parse_args()
    w = WorkspaceClient(profile=a.profile)
    print(f"Workspace: {w.config.host}")
    items = inventory(w)
    show(items)
    if a.dry_run or not items:
        return
    if a.stop_only:
        if any(k == "app" for k, *_ in items):
            w.apps.stop(APP)
            print(f"app {APP} stopped (start it again with: databricks apps start {APP})")
        return
    if not a.yes and input("Type DELETE to delete all of the above: ").strip() != "DELETE":
        sys.exit("Cancelled")
    failed = 0
    for kind, name, _, fn in items:
        try:
            fn()
            print(f"  deleted {kind}: {name}")
        except (NotFound, ResourceDoesNotExist):
            print(f"  already gone {kind}: {name}")
        except Exception as e:  # noqa: BLE001
            failed += 1
            print(f"  FAILED {kind}: {name}: {e}")
    print("Checking again...")
    left = inventory(w)
    show(left)
    sys.exit(1 if failed or left else 0)


if __name__ == "__main__":
    main()
