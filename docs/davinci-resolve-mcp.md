# Connect Claude Code to DaVinci Resolve (MCP Server)

This guide sets up a **Model Context Protocol (MCP) server** so Claude Code can
control **DaVinci Resolve** directly — creating timelines, importing media,
setting up renders, color grading, Fusion work, and more — by talking to
Resolve's built-in scripting API.

> **Important — this runs on _your_ computer, not in the cloud.**
> The MCP server connects to Resolve's **local** scripting API, so it must run
> on the same machine where DaVinci Resolve is installed. It cannot run inside a
> remote/cloud Claude Code session. Do the steps below on your own Mac or PC.

---

## What you need first

| Requirement | Notes |
|-------------|-------|
| **DaVinci Resolve _Studio_ 18.5+** | The **free** edition does **not** allow external scripting. You need the paid Studio version. |
| **Python 3.10–3.12** | 3.13/3.14 also work on recent builds. Check with `python3 --version`. |
| **Claude Code** installed locally | The CLI or IDE extension on the same machine as Resolve. |
| **Node.js** (for the easy installer) | Only needed for Option A below. |

---

## Step 1 — Turn on external scripting in Resolve

1. Open **DaVinci Resolve**.
2. Go to **DaVinci Resolve → Preferences** (macOS) or **Preferences** (Windows).
3. Open the **General** tab (**System** section).
4. Find **External scripting using** and set it to **Local**.
5. Click **Save** and restart Resolve.

If you skip this, the MCP server will connect but every command fails with a
"can't reach Resolve" error.

---

## Step 2 — Install the MCP server

We use [`samuelgursky/davinci-resolve-mcp`](https://github.com/samuelgursky/davinci-resolve-mcp),
the most widely used implementation, which has first-class Claude Code support.

### Option A — Automated installer (recommended)

This creates a managed Python environment, auto-detects your Resolve paths, and
**writes the Claude Code `.mcp.json` for you**:

```bash
npx davinci-resolve-mcp setup
```

When it asks which client to configure, choose **Claude Code**. When it
finishes, skip to Step 3.

### Option B — Manual install

```bash
git clone https://github.com/samuelgursky/davinci-resolve-mcp.git
cd davinci-resolve-mcp
python install.py
```

Note the full path to the cloned folder — you'll need it below.

---

## Step 3 — Point Claude Code at the server

If you used **Option A**, this is already done. For a **manual** setup, edit the
[`.mcp.json`](../.mcp.json) at the root of this repo (Claude Code reads it
automatically when you open the project) and replace the placeholder path.

### macOS

```json
{
  "mcpServers": {
    "davinci-resolve": {
      "command": "python3",
      "args": ["/full/path/to/davinci-resolve-mcp/src/server.py"],
      "env": {
        "RESOLVE_SCRIPT_API": "/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting",
        "RESOLVE_SCRIPT_LIB": "/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Libraries/Fusion/fusionscript.so",
        "PYTHONPATH": "/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules"
      }
    }
  }
}
```

### Windows

```json
{
  "mcpServers": {
    "davinci-resolve": {
      "command": "python",
      "args": ["C:\\full\\path\\to\\davinci-resolve-mcp\\src\\server.py"],
      "env": {
        "RESOLVE_SCRIPT_API": "C:\\ProgramData\\Blackmagic Design\\DaVinci Resolve\\Support\\Developer\\Scripting",
        "RESOLVE_SCRIPT_LIB": "C:\\Program Files\\Blackmagic Design\\DaVinci Resolve\\fusionscript.dll",
        "PYTHONPATH": "C:\\ProgramData\\Blackmagic Design\\DaVinci Resolve\\Support\\Developer\\Scripting\\Modules"
      }
    }
  }
}
```

> Replace the `args` path with wherever you cloned the repo. If you used the
> automated installer, `command` will instead point at the managed virtual
> environment's Python (e.g. `.../venv/bin/python`) — that's expected.

Alternatively, register it from the CLI without editing files:

```bash
claude mcp add davinci-resolve -- python3 /full/path/to/davinci-resolve-mcp/src/server.py
```

(Then add the three `env` variables above via `claude mcp` or the `.mcp.json`.)

---

## Step 4 — Verify the connection

1. **Open DaVinci Resolve** and open (or create) a project. The server can only
   talk to Resolve while it's running.
2. Start **Claude Code** in this project folder.
3. Approve the `davinci-resolve` MCP server when Claude Code prompts you.
4. Check it's connected:

   ```bash
   claude mcp list
   ```

   `davinci-resolve` should show as **connected**.
5. Ask Claude something like: *"List the timelines in my current Resolve
   project."* If it answers with real data, you're connected. 🎬

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| Server connects but every command fails | Resolve isn't running, or **External scripting** isn't set to **Local** (Step 1). |
| "Module `DaVinciResolveScript` not found" | The `RESOLVE_SCRIPT_API` / `PYTHONPATH` env values are wrong — double-check the paths for your OS. |
| Scripting options are missing in Preferences | You're on the **free** edition. External scripting requires DaVinci Resolve **Studio**. |
| `python3: command not found` | Install Python 3.10–3.12 and make sure it's on your PATH. |
| Server won't start | Confirm the `args` path points to the real `src/server.py` file. |

---

## References

- [samuelgursky/davinci-resolve-mcp](https://github.com/samuelgursky/davinci-resolve-mcp) — the server used here
- [Model Context Protocol](https://modelcontextprotocol.io) — what MCP is
- [Claude Code MCP docs](https://code.claude.com/docs) — managing MCP servers in Claude Code
