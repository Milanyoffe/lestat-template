#!/usr/bin/env bash
# Lestat bootstrap for the official RunPod ComfyUI image (runpod/comfyui).
#
# RunPod template "Container Start Command":
#   bash -c "curl -fsSL https://raw.githubusercontent.com/Milanyoffe/lestat-template/main/runpod/bootstrap.sh -o /tmp/lestat.sh && bash /tmp/lestat.sh || exec /start.sh"
#
# What it does on every pod start:
#   1. Clones (first start) or updates (later starts) the Lestat repo into /workspace/.lestat/src.
#      New workflows reach every pod this way, with no image rebuild.
#   2. Starts the Lestat Installer on port 3000 once ComfyUI exists on the volume.
#   3. Hands over to the image's own /start.sh, which runs ComfyUI (8188) and Jupyter (8888).
# Nothing here is fatal: if any Lestat step fails, ComfyUI still starts.

set -u
REPO_URL="${LESTAT_REPO:-https://github.com/Milanyoffe/lestat-template.git}"
BRANCH="${LESTAT_BRANCH:-main}"
BASE="/workspace/.lestat"
SRC="$BASE/src"
COMFY="${COMFYUI_DIR:-/workspace/runpod-slim/ComfyUI}"
PORT="${LAUNCHER_PORT:-3000}"
LOG="$BASE/installer.log"
# Lestat workflows need ComfyUI 0.46+; the official image ships 0.45.
COMFY_VERSION="${LESTAT_COMFY_VERSION:-v0.47.3}"

log() { echo "[lestat] $*"; }

find_python() {
  for c in "$COMFY/.venv/bin/python" "$COMFY/venv/bin/python" "$(dirname "$COMFY")/.venv/bin/python"; do
    [ -x "$c" ] && { echo "$c"; return; }
  done
  command -v python3.12 || command -v python3
}
mkdir -p "$BASE"

# ---- 1. get or update the repo ------------------------------------------
if [ -d "$SRC/.git" ]; then
  if git -C "$SRC" fetch --depth 1 origin "$BRANCH" >/dev/null 2>&1 && git -C "$SRC" reset --hard FETCH_HEAD >/dev/null 2>&1; then
    log "updated to $(git -C "$SRC" rev-parse --short HEAD)"
  else
    log "update failed, using the copy from last start"
  fi
else
  if git clone --depth 1 -b "$BRANCH" "$REPO_URL" "$SRC" >/dev/null 2>&1; then
    log "installed $(git -C "$SRC" rev-parse --short HEAD)"
  else
    log "could not download the Lestat repo ($REPO_URL)"
  fi
fi

# ---- 1b. bring ComfyUI to the pinned version ---------------------------
# Runs before the image starts ComfyUI. On a brand-new volume ComfyUI is not
# there yet, so the update happens on the second start (after installing).
if [ -d "$COMFY/.git" ]; then
  have="$(git -C "$COMFY" describe --tags --exact-match 2>/dev/null || echo unknown)"
  if [ "$have" != "$COMFY_VERSION" ]; then
    log "updating ComfyUI $have -> $COMFY_VERSION"
    if git -C "$COMFY" fetch --depth 1 origin tag "$COMFY_VERSION" >/dev/null 2>&1        && git -C "$COMFY" checkout -f "$COMFY_VERSION" >/dev/null 2>&1; then
      PIP_BREAK_SYSTEM_PACKAGES=1 "$(find_python)" -m pip install -q -r "$COMFY/requirements.txt" >>"$BASE/comfy-update.log" 2>&1         && log "ComfyUI is now $COMFY_VERSION" || log "ComfyUI requirements failed, see $BASE/comfy-update.log"
    else
      log "ComfyUI update failed, keeping $have"
    fi
  fi
elif [ -d "$COMFY" ]; then
  log "ComfyUI at $COMFY is not a git checkout, cannot update it"
fi

# ---- 2. start the installer in the background ---------------------------
start_installer() {
  # On a fresh volume the image copies ComfyUI into /workspace first. Wait for it (max 20 min).
  for _ in $(seq 1 240); do
    [ -f "$COMFY/main.py" ] && break
    sleep 5
  done
  [ -f "$COMFY/main.py" ] || { log "ComfyUI not found at $COMFY, installer not started"; return; }

  # Use the same Python as ComfyUI, so node requirements land in the right place.
  PY="$(find_python)"

  export COMFYUI_DIR="$COMFY" COMFY_PYTHON="$PY" PIP_BREAK_SYSTEM_PACKAGES=1
  export LESTAT_CATALOG="$SRC/catalog/workflows.json" LESTAT_WORKFLOWS="$SRC/workflows"
  log "installer on port $PORT (python: $PY)"
  exec "$PY" "$SRC/launcher/app.py" --port "$PORT" >>"$LOG" 2>&1
}
if [ -f "$SRC/launcher/app.py" ]; then
  ( start_installer ) &
fi

# ---- 3. hand over to the image's own start script -----------------------
if [ -x /start.sh ]; then
  exec /start.sh
fi
log "/start.sh not found in this image"
sleep infinity
