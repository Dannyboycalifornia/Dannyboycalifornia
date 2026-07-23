# DaVinci Resolve Bridge (control Resolve from your iPad)

DaVinci Resolve for iPad has **no scripting API**, so it can't be automated
directly. This bridge is the workaround: a tiny HTTP server that runs on a
**desktop** Mac/PC next to DaVinci Resolve **Studio** and exposes a few Resolve
actions over your network. Your iPad (via a Shortcut) then acts as a remote
control.

```
iPad Shortcut  ──HTTP──►  resolve-bridge (Mac/PC)  ──scripting API──►  DaVinci Resolve Studio
```

> The iPad triggers the work; a desktop copy of Resolve Studio actually does it.
> There is no way to drive the iPad Resolve app itself — that's a Blackmagic
> platform limitation, not something this code can bypass.

---

## What it can do

| Endpoint | Method | Action |
|----------|--------|--------|
| `/health` | GET | Is the server up + is Resolve reachable? (no auth) |
| `/project` | GET | Current project name, timeline count, current timeline |
| `/timelines` | GET | List all timeline names |
| `/timeline` | POST | Create an empty timeline (`{"name": "..."}`) |
| `/import` | POST | Import media into the pool (`{"paths": ["/abs/a.mov"]}`) |
| `/render` | POST | Queue the current timeline and start rendering (`{"preset": "...", "target_dir": "..."}`) |

These are a starting set — add your own endpoints by following the same pattern
in `app.py`.

---

## Setup (on the desktop machine that runs Resolve)

### 1. Enable external scripting
In DaVinci Resolve: **Preferences → General → External scripting using → Local**,
then restart Resolve. (Requires DaVinci Resolve **Studio**; the free edition
has no scripting.)

### 2. Put Resolve's scripting module on PYTHONPATH
The server imports `DaVinciResolveScript`, which ships with Resolve.

**macOS**
```bash
export RESOLVE_SCRIPT_API="/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting"
export RESOLVE_SCRIPT_LIB="/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Libraries/Fusion/fusionscript.so"
export PYTHONPATH="$PYTHONPATH:$RESOLVE_SCRIPT_API/Modules/"
```

**Windows (PowerShell)**
```powershell
$env:RESOLVE_SCRIPT_API="C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting"
$env:RESOLVE_SCRIPT_LIB="C:\Program Files\Blackmagic Design\DaVinci Resolve\fusionscript.dll"
$env:PYTHONPATH="$env:PYTHONPATH;$env:RESOLVE_SCRIPT_API\Modules\"
```

### 3. Install and run
```bash
cd resolve-bridge
pip install -r requirements.txt

export RESOLVE_BRIDGE_TOKEN="pick-a-long-random-secret"   # required
python app.py
```

The server listens on port `8765` by default (`PORT` env var to change).
Keep DaVinci Resolve **running** — the bridge can only act while Resolve is open.

Quick local test:
```bash
curl http://localhost:8765/health
```

### 4. Reach it from your iPad
- **Same Wi-Fi:** use the desktop's local IP, e.g. `http://192.168.1.50:8765`.
- **Anywhere:** put a tunnel in front of it (ngrok, playit.gg, Tailscale) exactly
  like the Instagram server in the main README, pointing at port `8765`.

### 5. Build the Shortcut
See [`shortcut/DaVinciResolveRemote.shortcut.json`](../shortcut/DaVinciResolveRemote.shortcut.json)
for the action-by-action layout. Replace `YOUR_DESKTOP` with your address from
step 4 and `YOUR_TOKEN` with your `RESOLVE_BRIDGE_TOKEN`. Add it to the Share
Sheet or Home Screen and you've got a Resolve remote on your iPad.

---

## Security notes

- **Always set `RESOLVE_BRIDGE_TOKEN`.** The server refuses to start without it
  unless you set `RESOLVE_BRIDGE_ALLOW_NO_AUTH=1` (loopback testing only). The
  token must be sent as the `X-Auth-Token` header or a `?token=` query param.
- This server can create timelines, import files, and start renders on your
  machine. Only expose it over networks/tunnels you trust, and prefer a private
  overlay network (e.g. Tailscale) over a public tunnel where possible.
- `/import` paths are resolved on the **desktop** machine, not the iPad.

---

## Prefer full control from a computer?

If you're working at a Mac/PC anyway, the [MCP server setup](../docs/davinci-resolve-mcp.md)
lets Claude Code drive Resolve directly with far more capability than this
bridge. The bridge exists specifically to give the **iPad** a way in.
