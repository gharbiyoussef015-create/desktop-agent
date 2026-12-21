# My-Clicky — a local AI desktop assistant

A HeyClicky-style AI buddy that lives on your Windows PC, built to run
**100% locally and free**: no cloud AI, no subscription, no account.
Screenshots only ever go to Ollama on `localhost`.

Type **one command** in the box and press **Enter** (or ▶ Do it) — he
decides from your verbs:

```
open Brave; click the search bar; type wassup
explain this code
aim at the green + button
launch VS Code; wait 3; click the Explorer icon
```

## Features

- 👀 **See & answer** — press `Ctrl+Alt+C` anywhere, or send any message
  (`hi`, `what's this`, `thanks`…): every order re-captures the screen first
  (live, never a stale window) → local vision model → answer in a small
  always-on-top window.
- 🎯 **Point** — resolves the target the reliable way first, in this order:
  **Windows UI Automation** matches control names to exact rectangles
  (instant, no model call) → **Windows OCR** reads on-screen text and
  matches it word-for-word (~0.4s) → vision fallback: a labelled coordinate
  grid is drawn on the screenshot for the generalist model to read, then a
  zoomed crop refines the aim. Draws a red target circle on screen.
  (A specialist grounding model was tried here and removed — the
  generalist + grid + crop-refine proved more accurate in this setup.)
- 🖱️ **Click** — same aiming, then a click. Default safety gate: a red
  circle plus in-window **✅ Yes / ❌ No** buttons (Yes has keyboard focus).
  Untick **Confirm clicks** for ⚡ auto-click mode (failsafe: slam the mouse
  to the top-left corner to abort). `open …` targets double-click.
- ▶️ **Multi-step Tasks** — `;`-separated orders run in sequence, each step
  re-screenshotting and re-aiming: `click`, `open`, `point`, `wait`,
  `type`, `key`, `launch`, `close`, `focus`, `search`.
- 🚀 **Launch apps by name** — `launch Brave` / `open VS Code` opens (or
  focuses, if already open) the app through Windows itself: Start Menu
  shortcuts → PATH → App Paths registry → URL protocols. No icon-hunting.
- 🗂️ **Known paths, close/focus, web search** — folders/files are indexed by
  name (Desktop/Documents/Downloads) so `open my-clicky folder` opens the
  path directly with no screenshot; `close <app>` gracefully closes its
  window(s), `focus <app>` brings the existing one forward, and
  `search <words>` opens a browser tab and types a Google search live.
- 🎙️ **Voice in** — press `Ctrl+Alt+V` to record, press again to stop: local
  Whisper transcribes in a second or two and drops the text in the box for
  review before Enter. (First use downloads the ~74 MB Whisper model.)
- 💬 **Guided social flows (supervised)** — `dm omar on Instagram: hi omar` (or
  `send omar a message on Discord saying hi`): searches by name instead of
  scrolling, points at the profile so you can verify it's the right person,
  types your text, and the final **Send always asks you** even in auto mode.
  ⚠️ Account automation can violate a platform's terms of service and may get
  an account flagged — keep it supervised and low-volume.
- ⏹ **Stop task** aborts a running sequence instantly.

## Requirements

- Windows 10/11
- Python **3.12** (the Windows OCR bindings (winsdk) have no 3.14 wheel yet;
  on Windows the `py` launcher is the easiest way: `py -3.12 -m venv .venv`)
- [Ollama](https://ollama.com) running locally, with a vision model:

```powershell
ollama pull qwen3.5:4b
```

## Setup & run

```powershell
# 1. Clone/download this repo, then enter the folder
cd my-clicky

# 2. Virtual environment (Python 3.12) + dependencies
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 3. Run (pythonw = no console window)
.\.venv\Scripts\pythonw.exe myclicky.py
```

> PowerShell execution-policy error on Activate? Either run
> `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`
> once, or just call `.\.venv\Scripts\python.exe myclicky.py` directly.
> (Any path works as long as the venv's Python, with the deps installed,
> is the one running the app.)

## How it works

```
You type / hotkey
  → 📸 screenshot (mss; window hides itself first)
  → 🧠 local vision model via Ollama (localhost only)
  → 💬 answer in the floating window
     🎯 point: grid overlay → coarse locate → 600×600 crop refine → marker
     🖱️ click: same aiming, your confirmation, then pyautogui clicks
     🚀 launch: Windows Start Menu / PATH / registry / protocol lookup
  → 💾 conversation kept in memory for follow-ups
```

- **Eyes:** `mss` screenshots, Pillow downscaling for talk mode, full
  resolution for aiming.
- **Brain:** Ollama (`qwen3.5:4b` for everything — talk, describe, and
  aiming via grid + crop-refine; `think: false`, `keep_alive` so it stays
  loaded). Swap models by editing `MODEL` at the top of `myclicky.py`.
- **Hands:** `pyautogui` mouse/keyboard, a fullscreen transparent marker
  window for pointing, Windows shell launching for apps.
- **Router:** deterministic keyword parsing (no extra model call) —
  `explain/what's this` → ask · `aim/point/show me/where is` → point ·
  `click/tap/press` → click · `open/go to <app>` → launch/focus by name ·
  `open <known folder>` → direct path · `open <folder/icon>` → double-click ·
  `close`/`focus`/`search` → window & browser verbs · `;`-chains → Task runner.

## Timing logs (opt-in)

Set `MYCLICKY_TIMING=1` (or pass `--timing`) to append one JSON line per
point/click request to `timing.log`: per-stage milliseconds (capture, UIA,
OCR, each vision call), total, resolved path, outcome, and Ollama's own
durations. Timings only — never screenshots, prompts, or responses.
Off by default (roadmap Step 1, see `ROADMAP.md`).

## Safety & privacy

- Screenshots are only taken when **you** press the hotkey or a command,
  and only sent to Ollama on your own machine. No cloud, no telemetry.
- Clicks (non-auto mode) and task steps are gated by the in-window
  ✅/❌ confirmation; **⏹ Stop task** and the pyautogui top-left-corner
  failsafe abort immediately.
- This is experimental automation: a local model's aim is approximate.
  Verify the red circle before confirming clicks, especially in
  ⚡ auto-click mode. Never point it at password/payment screens.

## Project layout

```
my-clicky/
├── myclicky.py        # the whole app (single file)
├── requirements.txt
├── LICENSE            # MIT
├── .gitignore
└── docs/
    └── PHASE1_BRIEF.md  # original Phase-1 spec this project grew from
```

## License

MIT — see [LICENSE](LICENSE). Copyright © 2026 Youssef Gharbi.
