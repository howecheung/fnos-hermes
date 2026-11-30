"""Knowledge base API (fnOS build)

GET  /api/knowledge                -> list (dir grouping, size, mtime)
GET  /api/knowledge?q=keyword      -> filtered by path/content, with snippet
GET  /api/knowledge?file=rel       -> note body
POST /api/knowledge                -> create or save a note

Writes are atomic (tmp + os.replace) and optimistic: the client sends the
mtime it read; a mismatch returns 409 with the current mtime so the UI can
ask before overwriting. Only files inside the vault are touched.
"""

import json
import os
import time
from pathlib import Path
from urllib.parse import parse_qs

_MAX_SCAN_BYTES = 256 * 1024
_SNIPPET_CHARS = 90
_MAX_NOTE_BYTES = 2 * 1024 * 1024


def _root() -> Path:
    env = os.environ.get("OBSIDIAN_VAULT_PATH")
    if env:
        return Path(env).expanduser()
    home = Path(os.environ.get("HERMES_HOME") or Path.home() / ".hermes")
    return home / "knowledge"


def _safe(rel: str) -> Path:
    root = _root().resolve()
    target = (root / rel).resolve()
    if root != target and root not in target.parents:
        raise ValueError("path outside vault")
    return target


def _safe_note_path(rel: str) -> Path:
    rel = str(rel or "").strip().replace("\\", "/")
    if not rel or rel.startswith("/") or ".." in rel.split("/"):
        raise ValueError("invalid path")
    if not rel.lower().endswith(".md"):
        raise ValueError("only .md notes are supported")
    if len(rel) > 200:
        raise ValueError("path too long")
    for segment in rel.split("/"):
        if not segment or segment.startswith("."):
            raise ValueError("invalid path")
    return _safe(rel)


def _snippet(text: str, needle: str) -> str:
    low = text.lower()
    idx = low.find(needle)
    if idx < 0:
        return ""
    start = max(0, idx - _SNIPPET_CHARS // 2)
    chunk = text[start : start + _SNIPPET_CHARS * 2]
    return " ".join(chunk.split())


def _list(needle: str = "") -> list:
    root = _root()
    if not root.exists():
        return []
    out = []
    for path in sorted(root.rglob("*.md")):
        rel = path.relative_to(root).as_posix()
        stat = path.stat()
        item = {"path": rel, "size": stat.st_size, "mtime": int(stat.st_mtime)}
        if needle:
            hit = needle in rel.lower()
            snippet = ""
            if not hit and stat.st_size <= _MAX_SCAN_BYTES:
                try:
                    text = path.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    text = ""
                if needle in text.lower():
                    hit = True
                    snippet = _snippet(text, needle)
            if not hit:
                continue
            item["snippet"] = snippet
        out.append(item)
    return out


def _send_json(handler, payload, status=200):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)
    return True


def handle_knowledge_get(handler, parsed) -> bool:
    query = parse_qs(parsed.query or "")
    try:
        if "file" in query:
            rel = query["file"][0]
            target = _safe(rel)
            if not target.is_file():
                raise ValueError("note not found")
            stat = target.stat()
            payload = {
                "ok": True,
                "path": rel,
                "size": stat.st_size,
                "mtime": int(stat.st_mtime),
                "content": target.read_text(encoding="utf-8", errors="replace"),
            }
        else:
            needle = (query.get("q") or [""])[0].strip().lower()
            payload = {
                "ok": True,
                "root": str(_root()),
                "query": needle,
                "files": _list(needle),
            }
        return _send_json(handler, payload)
    except Exception as exc:  # noqa: BLE001 - reported to the UI
        return _send_json(handler, {"ok": False, "error": str(exc)}, 400)


def _save(payload: dict) -> dict:
    rel = str(payload.get("file") or "").strip()
    content = payload.get("content")
    if not isinstance(content, str):
        raise ValueError("content is required")
    if len(content.encode("utf-8")) > _MAX_NOTE_BYTES:
        raise ValueError("note too large (2 MB limit)")
    target = _safe_note_path(rel)
    create = bool(payload.get("create"))

    if create:
        if target.exists():
            raise FileExistsError("note already exists")
    else:
        if not target.is_file():
            raise FileNotFoundError("note not found")
        expected = payload.get("mtime")
        if expected is not None:
            current = int(target.stat().st_mtime)
            try:
                mismatch = int(expected) != current
            except (TypeError, ValueError):
                mismatch = True
            if mismatch:
                return {"ok": False, "conflict": True, "mtime": current,
                        "error": "note changed on disk"}

    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".tmp-%d" % os.getpid())
    tmp.write_text(content, encoding="utf-8")
    os.chmod(tmp, 0o644)
    os.replace(tmp, target)
    now = int(target.stat().st_mtime)
    return {"ok": True, "path": rel, "mtime": now, "created": create}


def handle_knowledge_post(handler, parsed) -> bool:
    try:
        length = int(handler.headers.get("Content-Length") or 0)
        payload = json.loads(handler.rfile.read(length) or b"{}")
        result = _save(payload)
        status = 200 if result.get("ok") else 409
    except FileExistsError as exc:
        result, status = {"ok": False, "error": str(exc)}, 409
    except Exception as exc:  # noqa: BLE001
        result, status = {"ok": False, "error": str(exc)}, 400
    return _send_json(handler, result, status)
