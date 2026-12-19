#!/usr/bin/env python3
"""Sanitize n8n workflow exports. Usage: python scripts/sanitize_workflows.py _incoming _incoming/clean
Check only: python scripts/sanitize_workflows.py --check workflows"""
import json
import re
import sys
from pathlib import Path

KEEP = ("name", "nodes", "connections", "settings")
WEBHOOK = "n8n-nodes-base.webhook"
SHEET_URL = re.compile(r"(/spreadsheets/d/)[^/\s\"'?#]+")
BAD_PATTERNS = {
    "openai-key": re.compile(r"sk-[A-Za-z0-9]{20,}"),
    "ghp_": re.compile(r"ghp_"),
    "github_pat_": re.compile(r"github_pat_"),
    "private-key": re.compile(r"BEGIN PRIVATE KEY|private_key"),
    "telegram-token": re.compile(r"\d+:[A-Za-z0-9_-]{35}(?![A-Za-z0-9_-])"),
    "hardcoded-auth": re.compile(r"(?i)bearer\s+[A-Za-z0-9._-]{20,}|api[_-]?key[\"']?\s*[:=]\s*[\"']?[A-Za-z0-9._-]{16,}"),
}
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


def sheet_clean(v):
    """Replace spreadsheet ids; return (new value, count)."""
    if isinstance(v, str):
        new, n = SHEET_URL.subn(r"\1YOUR_SHEET_ID", v)
        return new, n
    if isinstance(v, dict):
        n = 0
        for k, x in v.items():
            v[k], c = sheet_clean(x)
            n += c
        return v, n
    if isinstance(v, list):
        n = 0
        for i, x in enumerate(v):
            v[i], c = sheet_clean(x)
            n += c
        return v, n
    return v, 0


def set_doc_id(p):
    """documentId: string or {value,...}; returns placeholders set."""
    d = p.get("documentId")
    if isinstance(d, str):
        p["documentId"] = "YOUR_SHEET_ID"
        return 1
    if isinstance(d, dict):
        d["value"] = "YOUR_SHEET_ID"
        if "cachedResultName" in d:
            d["cachedResultName"] = "YOUR_SHEET_ID"
        return 1
    return 0


def clean_node(node):
    """Returns (chat_placeholders, sheet_placeholders, had_literal_chat)."""
    chat = sheet = 0
    literal = False
    p = node.get("parameters")
    if not isinstance(p, dict):
        p = {}
    t = node.get("type")
    if t == "n8n-nodes-base.telegram":
        cid = p.get("chatId")
        if cid is not None and not str(cid).startswith("="):
            literal = True
            p["chatId"] = "YOUR_CHAT_ID"
            chat = 1
    elif t == "n8n-nodes-base.googleSheets":
        sheet += set_doc_id(p)
        p, extra = sheet_clean(p)
        sheet += extra
        node["parameters"] = p
    node.pop("webhookId", None)  # part of the live webhook URL
    if t == WEBHOOK:
        # n8n adds the workflow id to the URL when this is missing; the path is already public in the parameters
        node["webhookId"] = p.get("path", "")
    for k, c in (node.get("credentials") or {}).items():
        node["credentials"][k] = {"name": c["name"]} if isinstance(c, dict) and "name" in c else {}
    return chat, sheet, literal


def sanitize(wf):
    out = {k: wf[k] for k in KEEP if k in wf}
    out["active"] = False
    chat = sheet = 0
    literal_chat = set()
    for n in out.get("nodes", []):
        c, s, lit = clean_node(n)
        chat += c
        sheet += s
        if lit:
            literal_chat.add(n.get("name"))
    return out, chat, sheet, literal_chat


def walk(v, path=""):
    if isinstance(v, dict):
        for k, x in v.items():
            yield from walk(x, k)
    elif isinstance(v, list):
        for x in v:
            yield from walk(x, path)
    elif isinstance(v, str):
        yield path, v


def check(file, literal_chat):
    """Return list of failure strings (no values)."""
    fails = []
    try:
        text = file.read_text(encoding="utf-8")
        wf = json.loads(text)
    except Exception as e:
        return [f"{file.name}: invalid JSON ({type(e).__name__})"]
    if "pinData" in wf:
        fails.append(f"{file.name}: pinData present")
    if wf.get("active"):
        fails.append(f"{file.name}: active is true")
    for node in wf.get("nodes", []):
        path = (node.get("parameters") or {}).get("path", "")
        if "webhookId" in node and not (node.get("type") == WEBHOOK and node["webhookId"] == path):
            fails.append(f"{file.name}: node '{node.get('name')}' has webhookId")
    for node in wf.get("nodes", []):
        nn = node.get("name")
        for field, s in walk(node):
            for label, rx in BAD_PATTERNS.items():
                if rx.search(s):
                    fails.append(f"{file.name}: node '{nn}' field '{field}' matches {label}")
            if EMAIL.search(s):
                fails.append(f"{file.name}: node '{nn}' field '{field}' looks like an email")
        p = node.get("parameters", {}) or {}
        t = node.get("type")
        if t == "n8n-nodes-base.telegram":
            cid = str(p.get("chatId", ""))
            if cid.lstrip("-").isdigit():
                fails.append(f"{file.name}: node '{nn}' chatId is numeric")
            if nn in literal_chat and cid != "YOUR_CHAT_ID":
                fails.append(f"{file.name}: node '{nn}' missing YOUR_CHAT_ID")
        elif t == "n8n-nodes-base.googleSheets":
            if "YOUR_SHEET_ID" not in json.dumps(p):
                fails.append(f"{file.name}: node '{nn}' missing YOUR_SHEET_ID")
    return fails


def main(src, dst):
    src, dst = Path(src), Path(dst)
    dst.mkdir(parents=True, exist_ok=True)
    files = sorted(src.glob("*.json"))
    if not files:
        print("no input files")
        return 1
    first = json.loads(files[0].read_text(encoding="utf-8"))
    first = first[0] if isinstance(first, list) and first else first
    print("Top-level keys in first export:", ", ".join(first.keys()))

    results = []
    for f in files:
        data = json.loads(f.read_text(encoding="utf-8"))
        for wf in data if isinstance(data, list) else [data]:
            name = wf.get("name", "")
            if name.startswith("tmp-"):
                print(f"SKIP {name} (tmp-)")
                continue
            out, chat, sheet, lit = sanitize(wf)
            # ponytail: replace path separators only; assumes names are otherwise filename-safe
            target = dst / (re.sub(r'[\\/:*?"<>|]', "_", name) + ".json")
            target.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            results.append((target, len(out.get("nodes", [])), chat + sheet, lit))

    failed = False
    for target, nodes, ph, lit in results:
        fails = check(target, lit)
        failed |= bool(fails)
        print(f"{target.name}: nodes={nodes} placeholders={ph} {'FAIL' if fails else 'PASS'}")
        for m in fails:
            print("  -", m)
    return 1 if failed else 0


def check_dir(d):
    """Check already-sanitized files (used by the pre-commit hook)."""
    fails = [m for f in sorted(Path(d).glob("*.json")) for m in check(f, set())]
    print("\n".join(fails) or "workflows OK")
    return 1 if fails else 0


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--check":
        sys.exit(check_dir(sys.argv[2]))
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1], sys.argv[2]))
