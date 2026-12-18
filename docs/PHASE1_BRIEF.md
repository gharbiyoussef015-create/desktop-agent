# My-Clicky — Phase 1 Brief (give this exact brief to the model)

## Goal
Build a small local AI assistant for Windows, inspired by HeyClicky,
but 100% local and free (no cloud AI, no subscriptions).

Phase 1 only: **eyes + talk**. No mouse/keyboard automation yet.

## How Phase 1 must work
1. User presses a hotkey (e.g. Ctrl+Alt+C) OR clicks a "Capture" button.
2. App takes a screenshot of the screen (Windows 10/11).
3. App sends the screenshot (base64 image) to a LOCAL model via Ollama
   API at http://localhost:11434/api/chat
   - Default model: qwen2.5vl:3b (vision model; tell me if I should pull a different one)
   - Prompt to the model: describe what is on screen and answer the user's question.
     If no question typed yet, just describe the screen briefly.
4. Answer appears in a small floating, always-on-top window:
   - Shows "Thinking..." while waiting
   - Shows the model's answer text
   - Has a Close button
   - Has a text box so the user can ask a follow-up question about that same screenshot

## Constraints / requirements
- Windows 10/11, Python (explain how to create a venv and install deps)
- Beginner-friendly: simple code, comments in plain English, ONE main file if possible
- Recommended libs are fine: mss or Pillow for screenshot, requests for Ollama, tkinter for the floating window (tkinter ships with Python, no extra install)
- Must handle Ollama not running / model missing with a clear error message in the window (not a crash traceback)
- Screenshot must NEVER leave the PC (only sent to localhost Ollama)
- Keep it simple: hotkey is nice-to-have; a Capture button is acceptable for Phase 1

## Deliverables
1. The complete code
2. Exact steps to run it (venv, pip install, ollama pull <model>, python <file>.py)
3. A short "how it works" explanation I can understand as a student

## Out of scope (later phases, do NOT build now)
- Drawing on screen, mouse/keyboard automation, voice, browser control, memory
