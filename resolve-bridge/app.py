"""
DaVinci Resolve Bridge API

A small HTTP server that runs on the SAME Mac/PC as DaVinci Resolve Studio and
exposes a handful of Resolve scripting-API actions over the network. This lets
an iPad (via a Shortcut) — or anything that can make an HTTP request — trigger
real Resolve actions on the desktop.

Why this exists: DaVinci Resolve for iPad has no scripting API, so it cannot be
automated directly. This bridge puts the automation on a desktop copy of Resolve
Studio and turns your iPad into a remote control for it.

Requirements (on the desktop machine):
  - DaVinci Resolve *Studio* running, with Preferences > General >
    "External scripting using" set to Local.
  - The Resolve scripting module on PYTHONPATH (see resolve-bridge/README.md).
  - pip install -r requirements.txt

Security: set RESOLVE_BRIDGE_TOKEN and send it as the `X-Auth-Token` header
(or `?token=` query param). Without a token set, the server refuses to start
unless RESOLVE_BRIDGE_ALLOW_NO_AUTH=1 (loopback-only testing).
"""

import os
import sys
import functools

from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

AUTH_TOKEN = os.environ.get("RESOLVE_BRIDGE_TOKEN", "").strip()
ALLOW_NO_AUTH = os.environ.get("RESOLVE_BRIDGE_ALLOW_NO_AUTH") == "1"


# --------------------------------------------------------------------------- #
# Resolve connection
# --------------------------------------------------------------------------- #
def get_resolve():
    """
    Return the live Resolve application object, or raise a RuntimeError with a
    human-readable reason. Import is done lazily so the server can start (and
    report a clear error) even if the scripting module isn't wired up yet.
    """
    try:
        import DaVinciResolveScript as dvr_script  # provided by Resolve on PYTHONPATH
    except ImportError as exc:
        raise RuntimeError(
            "Could not import DaVinciResolveScript. Make sure Resolve's scripting "
            "modules are on PYTHONPATH — see resolve-bridge/README.md."
        ) from exc

    resolve = dvr_script.scriptapp("Resolve")
    if resolve is None:
        raise RuntimeError(
            "Resolve is not reachable. Is DaVinci Resolve Studio running with "
            "'External scripting using' set to Local?"
        )
    return resolve


def get_current_project():
    """Return the currently open project, or raise RuntimeError."""
    resolve = get_resolve()
    project = resolve.GetProjectManager().GetCurrentProject()
    if project is None:
        raise RuntimeError("No project is open in Resolve.")
    return project


# --------------------------------------------------------------------------- #
# Auth
# --------------------------------------------------------------------------- #
def require_auth(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        if AUTH_TOKEN:
            supplied = (
                request.headers.get("X-Auth-Token")
                or request.args.get("token")
                or ""
            ).strip()
            if supplied != AUTH_TOKEN:
                return jsonify({"error": "Unauthorized"}), 401
        return fn(*args, **kwargs)

    return wrapper


def resolve_error_response(exc):
    """Consistent error payload for Resolve/connection problems."""
    return jsonify({"error": str(exc)}), 502


# --------------------------------------------------------------------------- #
# Routes
# --------------------------------------------------------------------------- #
@app.route("/health", methods=["GET"])
def health():
    """Liveness + whether Resolve is currently reachable (no auth required)."""
    payload = {"status": "ok", "resolve": "unknown"}
    try:
        project = get_current_project()
        payload["resolve"] = "connected"
        payload["project"] = project.GetName()
    except RuntimeError as exc:
        payload["resolve"] = "unavailable"
        payload["detail"] = str(exc)
    return jsonify(payload)


@app.route("/project", methods=["GET"])
@require_auth
def project_info():
    """Basic info about the currently open project."""
    try:
        project = get_current_project()
    except RuntimeError as exc:
        return resolve_error_response(exc)

    timeline = project.GetCurrentTimeline()
    return jsonify({
        "name": project.GetName(),
        "timeline_count": project.GetTimelineCount(),
        "current_timeline": timeline.GetName() if timeline else None,
    })


@app.route("/timelines", methods=["GET"])
@require_auth
def list_timelines():
    """List all timeline names in the current project."""
    try:
        project = get_current_project()
    except RuntimeError as exc:
        return resolve_error_response(exc)

    count = project.GetTimelineCount()
    names = []
    for i in range(1, count + 1):
        tl = project.GetTimelineByIndex(i)
        if tl:
            names.append(tl.GetName())
    return jsonify({"count": count, "timelines": names})


@app.route("/timeline", methods=["POST"])
@require_auth
def create_timeline():
    """Create a new empty timeline. Body: {"name": "My Timeline"}."""
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or request.args.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Missing 'name'"}), 400

    try:
        project = get_current_project()
    except RuntimeError as exc:
        return resolve_error_response(exc)

    media_pool = project.GetMediaPool()
    timeline = media_pool.CreateEmptyTimeline(name)
    if timeline is None:
        return jsonify({"error": f"Resolve refused to create timeline '{name}'"}), 502

    return jsonify({"created": True, "timeline": timeline.GetName()})


@app.route("/import", methods=["POST"])
@require_auth
def import_media():
    """
    Import media files into the current project's media pool.
    Body: {"paths": ["/abs/path/a.mov", "/abs/path/b.mp4"]}.
    Paths must be reachable from the DESKTOP machine running Resolve.
    """
    data = request.get_json(silent=True) or {}
    paths = data.get("paths")
    if isinstance(paths, str):
        paths = [paths]
    if not paths or not isinstance(paths, list):
        return jsonify({"error": "Missing 'paths' (list of file paths)"}), 400

    try:
        project = get_current_project()
    except RuntimeError as exc:
        return resolve_error_response(exc)

    media_pool = project.GetMediaPool()
    items = media_pool.ImportMedia(paths) or []
    return jsonify({
        "requested": len(paths),
        "imported": len(items),
        "clips": [it.GetName() for it in items],
    })


@app.route("/render", methods=["POST"])
@require_auth
def start_render():
    """
    Queue the current timeline and start rendering.
    Optional body: {"preset": "H.265 Master", "target_dir": "/abs/output"}.
    """
    data = request.get_json(silent=True) or {}
    preset = (data.get("preset") or "").strip()
    target_dir = (data.get("target_dir") or "").strip()

    try:
        project = get_current_project()
    except RuntimeError as exc:
        return resolve_error_response(exc)

    if project.GetCurrentTimeline() is None:
        return jsonify({"error": "No current timeline to render"}), 400

    if preset and not project.LoadRenderPreset(preset):
        return jsonify({"error": f"Render preset not found: '{preset}'"}), 400

    if target_dir:
        project.SetRenderSettings({"TargetDir": target_dir})

    job_id = project.AddRenderJob()
    if not job_id:
        return jsonify({"error": "Resolve refused to add the render job"}), 502

    project.StartRendering(job_id)
    return jsonify({"rendering": True, "job_id": job_id})


# --------------------------------------------------------------------------- #
# Entrypoint
# --------------------------------------------------------------------------- #
if __name__ == "__main__":
    if not AUTH_TOKEN and not ALLOW_NO_AUTH:
        sys.exit(
            "Refusing to start without auth. Set RESOLVE_BRIDGE_TOKEN=<secret>, "
            "or RESOLVE_BRIDGE_ALLOW_NO_AUTH=1 for loopback-only testing."
        )
    port = int(os.environ.get("PORT", 8765))
    app.run(host="0.0.0.0", port=port, debug=False)
