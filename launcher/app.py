#!/usr/bin/env python3
"""Lestat Model Installer.

A small web app that runs next to ComfyUI inside the RunPod template.
It installs the models and custom nodes each Lestat workflow needs.

Standard library only, so it runs on any Python 3.10+ without pip.
Run with --demo to simulate everything (no network, no disk writes).
"""
import argparse
import hashlib
import shutil
import json
import os
import re
import subprocess
import sys
import threading
import time
import uuid
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VERSION = "0.1.0"
HERE = Path(__file__).resolve().parent
STATIC = HERE / "static"
CATALOG = Path(os.environ.get("LESTAT_CATALOG", HERE.parent / "catalog" / "workflows.json"))
COMFY = Path(os.environ.get("COMFYUI_DIR", "/workspace/runpod-slim/ComfyUI"))
MODELS = COMFY / "models"
NODES = COMFY / "custom_nodes"
WORKFLOWS_SRC = Path(os.environ.get("LESTAT_WORKFLOWS", HERE.parent / "workflows"))
WORKFLOWS_DST = COMFY / "user" / "default" / "workflows"
SETTINGS = Path(os.environ.get("LESTAT_SETTINGS", "/workspace/.lestat/settings.json"))
COMFY_PY = os.environ.get("COMFY_PYTHON", sys.executable)
RESTART_CMD = os.environ.get("COMFY_RESTART_CMD", "")

FOLDERS = ["checkpoints", "diffusion_models", "loras", "vae", "text_encoders", "clip_vision",
           "controlnet", "upscale_models", "embeddings", "sams", "ultralytics/bbox"]
SAFE_NAME = re.compile(r"^[\w.\-() ]{1,200}$")
GITHUB_REPO = re.compile(r"^https://github\.com/[\w.-]+/([\w.-]+?)(?:\.git)?/?$")
CHUNK = 1 << 20

DEMO = False
lock = threading.Lock()
wake = threading.Event()
jobs = []                      # newest last
demo_models = []               # demo mode: fake "downloaded" files
demo_nodes = set()
tokens = {"hf": os.environ.get("HF_TOKEN", ""), "civitai": os.environ.get("CIVITAI_TOKEN", "")}


class UserError(Exception):
    """An error whose message is safe and useful to show in the UI."""


# ---------------------------------------------------------------- settings

def load_settings():
    if DEMO or not SETTINGS.exists():
        return
    try:
        data = json.loads(SETTINGS.read_text())
        for k in tokens:
            tokens[k] = tokens[k] or data.get(k, "")
    except (OSError, ValueError):
        pass


def save_settings():
    if DEMO:
        return
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(tokens))
    os.chmod(SETTINGS, 0o600)


# ---------------------------------------------------------------- catalog

def catalog():
    return json.loads(CATALOG.read_text(encoding="utf-8"))


def model_path(folder, name):
    if folder not in FOLDERS:
        raise UserError("Unknown model folder.")
    if not name or not SAFE_NAME.match(name) or name.startswith("."):
        raise UserError("Bad file name.")
    path = (MODELS / folder / name).resolve()
    if not path.is_relative_to(MODELS.resolve()):
        raise UserError("Bad file path.")
    return path


def file_present(f):
    if DEMO:
        return any(m["folder"] == f["folder"] and m["name"] == f["name"] for m in demo_models)
    p = model_path(f["folder"], f["name"])
    return p.exists() and (not f.get("size") or abs(p.stat().st_size - f["size"]) < f["size"] * 0.02)


def node_present(n):
    return n["name"] in demo_nodes if DEMO else (NODES / n["name"]).is_dir()


def catalog_view():
    out = []
    for w in catalog()["workflows"]:
        files = [{**f, "present": file_present(f)} for f in w["files"]]
        nodes = [{**n, "present": node_present(n)} for n in w.get("nodes", [])]
        out.append({**w, "files": files, "nodes": nodes,
                    "size": sum(f.get("size", 0) for f in w["files"]),
                    "installed": all(f["present"] for f in files) and all(n["present"] for n in nodes)})
    return out


def models_on_disk():
    if DEMO:
        return list(demo_models)
    found = []
    for folder in FOLDERS:
        d = MODELS / folder
        if d.is_dir():
            for p in d.iterdir():
                if p.is_file() and not p.name.endswith(".part") and p.stat().st_size > 1_000_000:
                    found.append({"folder": folder, "name": p.name, "size": p.stat().st_size})
    return sorted(found, key=lambda m: (m["folder"], m["name"]))


def nodes_on_disk():
    if DEMO:
        return sorted(demo_nodes)
    return sorted(p.name for p in NODES.iterdir() if p.is_dir() and not p.name.startswith((".", "__"))) if NODES.is_dir() else []


# ---------------------------------------------------------------- jobs

def new_job(kind, title, steps):
    job = {"id": uuid.uuid4().hex[:10], "kind": kind, "title": title, "steps": steps,
           "status": "queued", "error": "", "done": 0, "total": sum(s.get("size") or 0 for s in steps),
           "speed": 0, "restart": False, "cancel": False, "created": time.time()}
    with lock:
        jobs.append(job)
        del jobs[:-40]
    wake.set()
    return job


def public(job):
    return {k: v for k, v in job.items() if k != "cancel"}


def worker():
    while True:
        with lock:
            job = next((j for j in jobs if j["status"] == "queued"), None)
        if not job:
            wake.wait()
            wake.clear()
            continue
        job["status"] = "running"
        try:
            for step in job["steps"]:
                if job["cancel"]:
                    job["status"] = "cancelled"
                    break
                step["state"] = "running"
                if step["type"] == "file":
                    download(job, step)
                elif step["type"] == "workflow":
                    install_workflow(step)
                else:
                    install_node(job, step)
                step["state"] = "done"
            else:
                job["status"] = "done"
        except UserError as e:
            job["status"], job["error"] = "error", str(e)
        except Exception as e:  # keep the worker alive whatever happens
            job["status"], job["error"] = "error", f"{type(e).__name__}: {e}"
        for s in job["steps"]:
            if s.get("state") == "running":
                s["state"] = "error" if job["status"] == "error" else "cancelled"
        job["speed"] = 0


def track(job, step, n, t0, base):
    step["done"] = step.get("done", 0) + n
    job["done"] += n
    dt = time.time() - t0
    if dt > 0.3:
        job["speed"] = int((step["done"] - base) / dt)


# ---------------------------------------------------------------- downloads

def auth_headers(url):
    host = urllib.parse.urlparse(url).hostname or ""
    if host.endswith("huggingface.co") and tokens["hf"]:
        return {"Authorization": "Bearer " + tokens["hf"]}
    return {}


def with_token(url):
    """Civitai redirects to signed storage URLs that reject an Authorization
    header, so its token goes in the query string of the first request only."""
    host = urllib.parse.urlparse(url).hostname or ""
    if host.endswith("civitai.com") and tokens["civitai"]:
        return url + ("&" if "?" in url else "?") + "token=" + urllib.parse.quote(tokens["civitai"])
    return url


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    """Follow redirects, but drop the Authorization header when the host changes."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and urllib.parse.urlparse(newurl).hostname != urllib.parse.urlparse(req.full_url).hostname:
            new.remove_header("Authorization")
        return new


opener = urllib.request.build_opener(SafeRedirect)


def verify(path, expected, job, step):
    step["state"] = "checking"
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            if job["cancel"]:
                raise UserError("Cancelled.")
            b = fh.read(8 * CHUNK)
            if not b:
                break
            h.update(b)
    if h.hexdigest() != expected.lower():
        path.unlink(missing_ok=True)
        raise UserError(f"{path.name} arrived damaged (checksum mismatch) and was deleted. Press install again.")


def filename_from(resp, url):
    cd = resp.headers.get("Content-Disposition", "")
    m = re.search(r"filename\*?=(?:UTF-8'')?\"?([^\";]+)", cd)
    name = urllib.parse.unquote(m.group(1)) if m else urllib.parse.unquote(urllib.parse.urlparse(url).path.rsplit("/", 1)[-1])
    return re.sub(r"[^\w.\-() ]", "_", name).strip() or "model.safetensors"


def download(job, step):
    if DEMO:
        return demo_download(job, step)
    if step.get("name"):
        dest = model_path(step["folder"], step["name"])
        if file_present(step):
            add = step.get("size") or dest.stat().st_size
            step["done"] = add
            job["done"] += add
            return
    else:
        dest = None

    part = (dest.with_name(dest.name + ".part") if dest else None)
    have = part.stat().st_size if part and part.exists() else 0
    headers = {"User-Agent": "lestat-installer/" + VERSION, **auth_headers(step["url"])}
    if have:
        headers["Range"] = f"bytes={have}-"
    try:
        resp = opener.open(urllib.request.Request(with_token(step["url"]), headers=headers), timeout=60)
    except urllib.error.HTTPError as e:
        host = urllib.parse.urlparse(step["url"]).hostname or ""
        if e.code in (401, 403) and "huggingface" in host:
            raise UserError("This file needs a Hugging Face token, and access approved on its page. Add the token in Settings.")
        if e.code in (401, 403) and "civitai" in host:
            raise UserError("This file needs a Civitai token. Add it in Settings.")
        raise UserError(f"Download failed with HTTP {e.code}.")
    except urllib.error.URLError as e:
        raise UserError(f"Could not reach the server: {e.reason}")

    with resp:
        if dest is None:
            step["name"] = filename_from(resp, step["url"])
            dest = model_path(step["folder"], step["name"])
            part = dest.with_name(dest.name + ".part")
            have = 0
        if resp.status != 206:
            have = 0
        length = int(resp.headers.get("Content-Length") or 0)
        total = have + length if length else 0
        if total and not step.get("size"):
            step["size"] = total
            job["total"] += total
        step["done"] = 0
        track(job, step, have, time.time(), 0)
        dest.parent.mkdir(parents=True, exist_ok=True)
        t0, base = time.time(), step["done"]
        with open(part, "ab" if have else "wb") as fh:
            while True:
                if job["cancel"]:
                    raise UserError("Cancelled. The partial file is kept, so the next try continues from here.")
                chunk = resp.read(CHUNK)
                if not chunk:
                    break
                fh.write(chunk)
                track(job, step, len(chunk), t0, base)
    if total and part.stat().st_size != total:
        raise UserError("The download stopped early. Press install again to continue it.")
    if step.get("sha256"):
        verify(part, step["sha256"], job, step)
    os.replace(part, dest)


def demo_download(job, step):
    size = step.get("size") or 2_300_000_000
    if not step.get("name"):
        step["name"] = filename_from(type("R", (), {"headers": {}})(), step["url"])
    if not step.get("size"):
        step["size"] = size
        job["total"] += size
    if file_present(step):
        step["done"] = size
        job["done"] += size
        return
    step["done"] = 0
    t0, seconds = time.time(), 1.2 + min(size / 6e9, 3.5)
    while step["done"] < size:
        if job["cancel"]:
            raise UserError("Cancelled.")
        time.sleep(0.1)
        n = min(size - step["done"], int(size / seconds * 0.1))
        track(job, step, n, t0, 0)
    with lock:
        demo_models.append({"folder": step["folder"], "name": step["name"], "size": size})


def install_node(job, step):
    if node_present(step):
        return
    if DEMO:
        time.sleep(0.8)
        demo_nodes.add(step["name"])
        job["restart"] = True
        return
    dest = NODES / step["name"]
    run(["git", "clone", "--depth", "1" if step.get("ref", "main") in ("main", "master") else "50",
         step["repo"], str(dest)], "git clone")
    ref = step.get("ref", "main")
    if ref not in ("main", "master"):
        run(["git", "-C", str(dest), "fetch", "--depth", "1", "origin", ref], "git fetch")
        run(["git", "-C", str(dest), "checkout", ref], "git checkout")
    req = dest / "requirements.txt"
    if req.exists():
        run([COMFY_PY, "-m", "pip", "install", "--no-cache-dir", "-r", str(req)], "pip install")
    job["restart"] = True


def install_workflow(step):
    """Copy the workflow JSON into ComfyUI's workflow browser."""
    name = step["file"]
    if not SAFE_NAME.match(name) or not name.endswith(".json"):
        raise UserError("Bad workflow file name.")
    if DEMO:
        time.sleep(0.3)
        return
    src = WORKFLOWS_SRC / name
    if not src.is_file():
        raise UserError(f"Workflow file {name} is missing from the template.")
    WORKFLOWS_DST.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, WORKFLOWS_DST / name)


def run(cmd, what):
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    if p.returncode != 0:
        tail = (p.stderr or p.stdout).strip().splitlines()[-3:]
        raise UserError(f"{what} failed: " + " | ".join(tail))


# ---------------------------------------------------------------- actions

def act_install(body):
    w = next((w for w in catalog()["workflows"] if w["id"] == body.get("id")), None)
    if not w:
        raise UserError("Unknown workflow.")
    with lock:
        if any(j["title"] == w["name"] and j["status"] in ("queued", "running") for j in jobs):
            raise UserError("This workflow is already in the queue.")
    steps = [{"type": "node", **n} for n in w.get("nodes", [])] + \
            [{"type": "file", **f} for f in w["files"]]
    if w.get("workflow"):
        steps.append({"type": "workflow", "file": w["workflow"], "name": w["workflow"], "size": 0})
    return public(new_job("workflow", w["name"], steps))


def act_model(body):
    url, folder = (body.get("url") or "").strip(), body.get("folder")
    if not url.startswith("https://"):
        raise UserError("Paste a direct https:// download link.")
    if folder not in FOLDERS:
        raise UserError("Choose where the model goes.")
    host = urllib.parse.urlparse(url).hostname or "link"
    return public(new_job("model", f"Custom model from {host}", [{"type": "file", "url": url, "folder": folder, "name": None}]))


def act_node(body):
    repo = (body.get("repo") or "").strip()
    m = GITHUB_REPO.match(repo)
    if not m:
        raise UserError("Paste a GitHub repository link, like https://github.com/owner/repo")
    name = m.group(1)
    return public(new_job("node", name, [{"type": "node", "name": name, "repo": repo, "ref": "main"}]))


def act_cancel(body):
    with lock:
        for j in jobs:
            if j["id"] == body.get("id") and j["status"] in ("queued", "running"):
                j["cancel"] = True
                if j["status"] == "queued":
                    j["status"] = "cancelled"
    return {"ok": True}


def act_settings(body):
    for k in tokens:
        if k in body:
            tokens[k] = (body[k] or "").strip()
    save_settings()
    return {"hf": bool(tokens["hf"]), "civitai": bool(tokens["civitai"])}


def act_restart(_):
    if DEMO:
        return {"message": "Demo: ComfyUI would restart now."}
    if not RESTART_CMD:
        return {"message": "Restart the pod, or ComfyUI from its own menu, to load the new nodes."}
    subprocess.Popen(RESTART_CMD, shell=True)
    return {"message": "ComfyUI is restarting. It takes about a minute."}


ACTIONS = {"/api/install": act_install, "/api/model": act_model, "/api/node": act_node,
           "/api/cancel": act_cancel, "/api/settings": act_settings, "/api/restart": act_restart}


def state():
    with lock:
        js = [public(j) for j in reversed(jobs)]
    return {"version": VERSION, "demo": DEMO, "catalog": catalog_view(), "jobs": js,
            "models": models_on_disk(), "nodes": nodes_on_disk(), "folders": FOLDERS,
            "tokens": {"hf": bool(tokens["hf"]), "civitai": bool(tokens["civitai"])},
            "catalogNote": catalog().get("note", "")}


# ---------------------------------------------------------------- http

TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png"}


class Handler(BaseHTTPRequestHandler):
    server_version = "lestat"

    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/api/health":
            return self.send(200, {"ok": True, "version": VERSION, "demo": DEMO})
        if path == "/api/state":
            return self.send(200, state())
        f = (STATIC / ("index.html" if path in ("/", "") else path.lstrip("/"))).resolve()
        if f.is_relative_to(STATIC) and f.is_file() and f.suffix in TYPES:
            return self.send(200, f.read_bytes(), TYPES[f.suffix])
        self.send(404, {"error": "Not found"})

    def do_POST(self):
        fn = ACTIONS.get(urllib.parse.urlparse(self.path).path)
        if not fn:
            return self.send(404, {"error": "Not found"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(min(n, 65536)) or b"{}")
            self.send(200, fn(body))
        except UserError as e:
            self.send(400, {"error": str(e)})
        except (ValueError, TypeError):
            self.send(400, {"error": "Bad request."})


def main():
    global DEMO
    ap = argparse.ArgumentParser(description="Lestat Model Installer")
    ap.add_argument("--port", type=int, default=int(os.environ.get("LAUNCHER_PORT", 3000)))
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--demo", action="store_true", help="simulate downloads, touch nothing")
    a = ap.parse_args()
    DEMO = a.demo or os.environ.get("LESTAT_DEMO") == "1"
    load_settings()
    threading.Thread(target=worker, daemon=True).start()
    print(f"Lestat installer {VERSION} on port {a.port}{' (demo)' if DEMO else ''}", flush=True)
    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
