---
name: chrome-same-profile
description: Drive the user's everyday Chrome (their original, logged-in profile) through the chrome-devtools MCP or raw CDP, with Chrome's "Allow remote debugging?" prompt clicked automatically. Use when a task needs the user's own logged-in Chrome session (Gmail, Play Console, Gemini, dashboards) instead of a fresh browser profile, or when chrome-devtools MCP times out on connect. Windows only for the auto-allow part.
---

# Chrome, same original profile

Chrome 144+ can expose the user's normal profile for debugging without restarting it with
`--remote-debugging-port`. The catch: **every new debugging connection shows an
"Allow remote debugging?" dialog** in Chrome, and the MCP times out while it waits.
This skill clicks that dialog for you and keeps the connection count to one.

`SKILL_DIR` below means the folder this file is in.

## One-time setup (the user does this)

1. Open `chrome://inspect/#remote-debugging` and turn on **Allow remote debugging**.
   Chrome then writes `DevToolsActivePort` into its user-data folder.
2. Add the MCP server (user scope, so every project gets it):
   ```
   claude mcp add chrome-devtools --scope user -- npx -y chrome-devtools-mcp@latest --autoConnect
   ```
   `--autoConnect` attaches to the running Chrome via `DevToolsActivePort`.
   Do **not** use `--userDataDir` or `--isolated`: those launch a separate, empty profile.
3. For the raw-CDP bridge only: `pip install websocket-client`.

## Every time you need Chrome

1. **Start the auto-allow watcher in the background first**, time-limited:
   ```powershell
   powershell -ExecutionPolicy Bypass -File "$SKILL_DIR/scripts/ChromeAutoAllowDebug.ps1" -Minutes 30
   ```
   Run it with `run_in_background`. Never use `-Minutes 0` unattended.
2. Use the `mcp__chrome-devtools__*` tools (`list_pages`, `navigate_page`, `take_snapshot`, ...).
   If the MCP failed to connect at session start, it was waiting on the prompt: ask the user to
   reconnect it with `/mcp` once the watcher is running.
3. **Stop the watcher (TaskStop) as soon as the Chrome work is done.**

## Scripts that call CDP directly: use the bridge

Each new websocket is a new prompt. For your own Python/Node scripts, start one persistent
connection and send commands through it:

```powershell
python "$SKILL_DIR/scripts/cdp_bridge.py"      # run_in_background, after the watcher
```

Then `POST http://127.0.0.1:9333/cmd` with `{"method": "...", "params": {...}, "sessionId": "..."}`.
Open tabs with `Target.createTarget`, attach with `Target.attachToTarget` (`flatten: true`), then use
`Page.navigate` / `Runtime.evaluate` with the returned `sessionId`. `GET /ping` checks it is up.

Env vars: `CHROME_USER_DATA` (Beta/Canary or non-Windows user-data folder), `BRIDGE_PORT` (default 9333),
`CDP_HTTP` (fallback when Chrome was started with `--remote-debugging-port`).

## Troubleshooting

- **MCP `CONNECT_TIMEOUT`**: the prompt was not answered. Start the watcher, then `/mcp` reconnect.
- **Instant `403` / no prompt / no `DevToolsActivePort`**: remote debugging is off for this Chrome
  session. The user must re-enable it in `chrome://inspect/#remote-debugging`.
- **`/json/version` returns 404**: normal in this mode. Read the websocket path from `DevToolsActivePort`.
- **Watcher sees nothing in a non-English Chrome**: pass `-DialogTitle` and `-ButtonName` with the
  localized text. Use `-DryRun` to check it finds the button without clicking.

## Security

While the watcher runs, **any** local program that connects to Chrome's debug port gets full control
of the logged-in browser (cookies, sessions, email). Keep it time-limited and stop it when done.
