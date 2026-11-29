# chrome-same-profile — Claude Code skill

Let Claude Code drive **your everyday Chrome** (same profile, already logged in) through the
[chrome-devtools MCP](https://github.com/ChromeDevTools/chrome-devtools-mcp), without clicking
Chrome's **"Allow remote debugging?"** dialog every time.

- `scripts/ChromeAutoAllowDebug.ps1` — Windows UI Automation watcher that clicks **Allow** on that dialog, for a set number of minutes.
- `scripts/cdp_bridge.py` — keeps one CDP websocket open and serves it on `http://127.0.0.1:9333`, so your own scripts trigger one prompt instead of one per run.
- `SKILL.md` — tells Claude when and how to use them.

## Install

```powershell
git clone https://github.com/monudelhi1995/ClaudeSkill-ChromeMCP-SameProfile "$env:USERPROFILE\.claude\skills\chrome-same-profile"
claude mcp add chrome-devtools --scope user -- npx -y chrome-devtools-mcp@latest --autoConnect
```

Then in Chrome open `chrome://inspect/#remote-debugging` and turn on **Allow remote debugging**.
For the bridge: `pip install websocket-client`.

## Use

Ask Claude for anything that needs your logged-in browser ("check my Play Console", "make an icon in Gemini").
The skill starts the watcher, uses the MCP, and stops the watcher afterwards.

Manual run:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\ChromeAutoAllowDebug.ps1 -Minutes 30
powershell -ExecutionPolicy Bypass -File scripts\ChromeAutoAllowDebug.ps1 -DryRun   # find, don't click
```

## Requirements

- Windows (the watcher uses .NET UI Automation). The bridge and MCP setup also work on macOS/Linux; there you click Allow yourself.
- Chrome 144 or newer.
- Node.js (for `npx`), Python 3 for the bridge.

## Security warning

While the watcher runs, **any local program** that connects to Chrome's debug port gets full control of your
logged-in browser. Keep it time-limited (`-Minutes`) and stop it when done.
