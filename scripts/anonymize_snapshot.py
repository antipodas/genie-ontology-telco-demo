"""Remove workspace-specific values from the snapshots written for the app.

The snapshots are committed to the repository, so they must not contain the
workspace host, the workspace id (`?o=...`) or object ids (UUIDs, numeric
notebook ids, 32-character hex ids). Every distinct id is replaced by a stable
placeholder (`id-1`, `id-2`, ...), so the graph keeps its edges and node keys.
The links therefore point to `https://<your-workspace-host>/...` and are only
useful after you rebuild the snapshot against your own workspace.
"""
import json
import re

UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
HEX32 = re.compile(r"\b[0-9a-f]{32}\b")
DIGITS = re.compile(r"(?<![0-9A-Za-z_.-])\d{8,}(?![0-9A-Za-z_.-])")
WS_PARAM = re.compile(r"\?o=\d+")


def anonymize(obj, host: str):
    """Return a copy of `obj` (JSON-compatible) with host, workspace and object ids replaced."""
    mapping: dict[str, str] = {}

    def placeholder(value: str) -> str:
        if value not in mapping:
            mapping[value] = f"id-{len(mapping) + 1}"
        return mapping[value]

    def clean(text: str) -> str:
        text = text.replace(host, "https://<your-workspace-host>")
        text = WS_PARAM.sub("?o=<workspace-id>", text)
        text = UUID.sub(lambda m: placeholder(m.group(0)), text)
        text = HEX32.sub(lambda m: placeholder(m.group(0)), text)
        text = DIGITS.sub(lambda m: placeholder(m.group(0)), text)
        return text

    def walk(value):
        if isinstance(value, dict):
            return {k: walk(v) for k, v in value.items()}
        if isinstance(value, list):
            return [walk(v) for v in value]
        if isinstance(value, str):
            return clean(value)
        return value

    return walk(obj)
