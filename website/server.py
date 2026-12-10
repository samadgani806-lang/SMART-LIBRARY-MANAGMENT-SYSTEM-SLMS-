#!/usr/bin/env python3
"""SLMS prototype distribution site.

Serves the static site in ``website/`` and builds the prototype archive from the
repository source on demand, so the download always matches the checkout.

Standard library only - nothing to install.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import subprocess
import zipfile
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "website")
PORT = int(os.environ.get("PORT", "3000"))

MIME = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".ico": "image/x-icon",
    ".txt": "text/plain; charset=utf-8",
}

SOURCE_DIRS = ("SERVICES", "UTILES", "DATABASE")


def source_files():
    """The files that make up the downloadable prototype, in stable order."""
    files = []
    for name in sorted(os.listdir(ROOT)):
        path = os.path.join(ROOT, name)
        if os.path.isfile(path) and (name.endswith(".py") or name.lower() == "readme.md"):
            files.append(name)
    for directory in SOURCE_DIRS:
        dirpath = os.path.join(ROOT, directory)
        if not os.path.isdir(dirpath):
            continue
        for name in sorted(os.listdir(dirpath)):
            if name.endswith((".py", ".json")):
                files.append(f"{directory}/{name}")
    return files


def read_meta():
    try:
        with open(os.path.join(ROOT, "UTILES", "CONSTANT.py"), encoding="utf-8") as handle:
            text = handle.read()
    except OSError:
        return "1.0", "SLMS"
    version = re.search(r"VERSION\s*=\s*[\"']?([\w.\-]+)", text)
    name = re.search(r"APP_NAME\s*=\s*[\"']([^\"']+)", text)
    return (version.group(1) if version else "1.0"), (name.group(1) if name else "SLMS")


def git(*args):
    try:
        result = subprocess.run(
            ["git", "-C", ROOT, *args],
            capture_output=True,
            text=True,
            timeout=6,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip()


def commit_info():
    raw = git("log", "-1", "--pretty=format:%h%x1f%ad%x1f%s", "--date=short")
    if not raw:
        return None
    parts = raw.split("\x1f")
    if len(parts) < 3:
        return None
    return {"hash": parts[0], "date": parts[1], "subject": parts[2]}


def build_log(limit=5):
    raw = git("log", f"-{limit}", "--pretty=format:%h%x1f%ad%x1f%s", "--date=short")
    if not raw:
        return []
    entries = []
    for line in raw.splitlines():
        parts = line.split("\x1f")
        if len(parts) >= 3:
            entries.append({"hash": parts[0], "date": parts[1], "subject": parts[2]})
    return entries


def human_size(size):
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


def run_notes(version, files, built):
    modules = "\n".join(f"  {name}" for name in files)
    return f"""SLMS - SMART LIBRARY MANAGEMENT SYSTEM
Prototype build v{version} - packaged {built}

QUICK START
  1. Unzip this archive.
  2. Open a terminal in the slms-prototype folder.
  3. Run:  python main.py
  Requires Python 3.8 or newer. No third-party packages.

CONTENTS
{modules}

STATUS
  Book management (add / view / edit / delete) and member management are
  implemented. Borrow, search, reports, backup and restore are still under
  test - this is a prototype, not a release.

DATA
  Writes go straight to DATABASE/*.json. Back up those files before running
  destructive operations.
"""


_archive_cache = {}


def archive():
    files = source_files()
    signature = tuple(
        (rel, os.stat(os.path.join(ROOT, rel)).st_size, os.stat(os.path.join(ROOT, rel)).st_mtime_ns)
        for rel in files
    )
    cached = _archive_cache.get("value")
    if cached and cached["signature"] == signature:
        return cached

    version, _ = read_meta()
    newest = max(os.stat(os.path.join(ROOT, rel)).st_mtime for rel in files)
    built = datetime.fromtimestamp(newest).astimezone().strftime("%Y-%m-%d %H:%M")

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as bundle:
        for rel in files:
            with open(os.path.join(ROOT, rel), "rb") as handle:
                bundle.writestr(f"slms-prototype/{rel}", handle.read())
        bundle.writestr("slms-prototype/HOW-TO-RUN.txt", run_notes(version, files, built))

    data = buffer.getvalue()
    value = {
        "signature": signature,
        "data": data,
        "sha256": hashlib.sha256(data).hexdigest(),
        "files": files,
        "built": newest,
    }
    _archive_cache["value"] = value
    return value


def build_info():
    bundle = archive()
    version, name = read_meta()
    commit = commit_info()
    built = datetime.fromtimestamp(bundle["built"]).astimezone()
    if commit:
        try:
            built = datetime.strptime(commit["date"], "%Y-%m-%d")
        except ValueError:
            pass
    loc = 0
    for rel in bundle["files"]:
        if rel.endswith(".py"):
            with open(os.path.join(ROOT, rel), encoding="utf-8", errors="replace") as handle:
                loc += sum(1 for _ in handle)
    size = len(bundle["data"])
    return {
        "name": name,
        "version": version,
        "size_bytes": size,
        "size_label": human_size(size),
        "sha256": bundle["sha256"],
        "sha256_short": bundle["sha256"][:16],
        "build_date": built.isoformat(timespec="seconds"),
        "build_date_label": built.strftime("%d %b %Y").upper(),
        "file_count": len(bundle["files"]),
        "loc": loc,
        "commit": commit,
    }


def snippet(path):
    allowed = {rel for rel in source_files() if rel.endswith(".py")}
    if path not in allowed:
        return None
    with open(os.path.join(ROOT, path), encoding="utf-8", errors="replace") as handle:
        lines = handle.read().splitlines()
    shown = lines[:60]
    return {
        "path": path,
        "total_lines": len(lines),
        "shown_lines": len(shown),
        "text": "\n".join(shown),
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "SLMS/1.0"

    def log_message(self, fmt, *args):  # quieter, one line per request
        print(f"{self.address_string()} {fmt % args}", flush=True)

    # -- responses ---------------------------------------------------------
    def send_body(self, status, body, content_type, extra=None, head_only=False):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if not head_only:
            self.wfile.write(body)

    def send_json(self, payload, status=200, head_only=False):
        body = json.dumps(payload).encode("utf-8")
        self.send_body(status, body, MIME[".json"], head_only=head_only)

    def send_text(self, status, message, head_only=False):
        self.send_body(status, message.encode("utf-8"), MIME[".txt"], head_only=head_only)

    # -- routes ------------------------------------------------------------
    def do_HEAD(self):
        self.route(head_only=True)

    def do_GET(self):
        self.route(head_only=False)

    def route(self, head_only=False):
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            if path == "/api/build-info":
                self.send_json(build_info(), head_only=head_only)
                return
            if path == "/api/build-log":
                entries = build_log()
                self.send_json({"available": bool(entries), "entries": entries}, head_only=head_only)
                return
            if path == "/api/source":
                requested = parse_qs(parsed.query).get("path", [""])[0]
                payload = snippet(unquote(requested))
                if payload is None:
                    self.send_json({"error": "not found"}, status=404, head_only=head_only)
                else:
                    self.send_json(payload, head_only=head_only)
                return
            if path in ("/download", "/download/", "/download/slms-prototype.zip"):
                self.send_archive(head_only=head_only)
                return
            self.send_static(path, head_only=head_only)
        except BrokenPipeError:
            pass
        except Exception as error:  # keep the site up, report the fault
            print(f"error handling {self.path}: {error!r}", flush=True)
            self.send_text(500, "internal error", head_only=head_only)

    def send_archive(self, head_only=False):
        bundle = archive()
        version, _ = read_meta()
        filename = f"slms-prototype-v{version}.zip"
        self.send_body(
            200,
            bundle["data"],
            "application/zip",
            extra={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "X-Checksum-Sha256": bundle["sha256"],
            },
            head_only=head_only,
        )

    def send_static(self, path, head_only=False):
        rel = unquote(path).lstrip("/")
        if not rel:
            rel = "index.html"
        site_root = os.path.realpath(SITE)
        target = os.path.realpath(os.path.join(site_root, rel))
        if target != site_root and not target.startswith(site_root + os.sep):
            self.send_text(404, "not found", head_only=head_only)
            return
        if os.path.isdir(target):
            target = os.path.join(target, "index.html")
        if not os.path.isfile(target):
            self.send_text(404, "not found", head_only=head_only)
            return
        extension = os.path.splitext(target)[1].lower()
        with open(target, "rb") as handle:
            body = handle.read()
        self.send_body(
            200,
            body,
            MIME.get(extension, "application/octet-stream"),
            head_only=head_only,
        )


def main():
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    server.daemon_threads = True
    print(f"SLMS prototype site on http://0.0.0.0:{PORT}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
