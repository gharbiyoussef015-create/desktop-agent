# My-Clicky Roadmap

Single source of truth for what is done, what is next, and how each step is verified.
**Rules:** implement one slice → run its verification → tick it here → commit. Off-by-default flags stay opt-in. Smallest diff that proves the point. Never retry a write action.

---

## ✅ Done (v1 complete)

| # | What | Verified by |
|---|---|---|
| 1 | Capture + talk (hotkey, floating window, Ollama local) | live |
| 2 | Point (grid read → crop refine → on-screen marker) | trophy targets |
| 3 | Click (+ in-window Yes/No gate, double-click for "open", auto-click toggle) | counter 0→1 |
| 4 | Multi-step tasks (`;` chains, Stop) | live |
| 5 | Launch/focus apps by name (focus-first) | Brave live |
| 6 | One-box router (verbs decide mode) | golden tests |
| 7 | UIA resolver → OCR resolver (en+fr) → vision fallback | Brave 1.4 s · OCR 0.4 s |
| 8 | Timing logs (opt-in, `timing.log`) | UIA 0.9 s · vision 47 s |
| 9 | Coordinate validation + untrusted-text prompt rule | 10/10 cases |
| 10 | Defer grid / no PNG round-trip | grid count test |
| 11 | Context A/B 4096 vs 8192 → keep 8192 (identical, no truncation) | 2060 tokens both |
| 12 | Image-size A/B → 1280 was faster but **reverted** on user preference | see Parked |
| 13 | Verifier (screen-diff after click) + golden suite (`tests/test_golden.py`, 23 checks) | green |
| 14 | Voice in (Ctrl+Alt+V, Whisper, VAD + silence guard) | round-trip |
| 15 | Voice out (Piper, Speak-answers toggle, temp WAV deleted) | spoken |
| 16 | Barge-in (voice "stop" while busy) | spoken WAV test |
| 17 | Universal ⏹ Stop (tasks, locates, clicks, answers, recording) | live |
| 18 | Typed barge-in (new order supersedes running one, generation-tagged) | redirect test |
| 19 | Live mode (every conversational order re-captures the screen) | live |
| 20 | Guided social flows (`dm <name> on <app>: <text>`, guarded Send) | plan + abort test |

## 🚧 Next slices (from HeyClicky design + security review, Dec 22)

### Slice A — P0 security policy  ← IN PROGRESS
- [x] A1 **Stop invalidates everything**: `stop_all` bumps the order generation; voice transcripts and async errors are generation-tagged so late results can never mutate a new order.
- [x] A2 **Never auto-retry a write**: a click that shows no screen change is reported as "outcome unknown" (one attempt only), never repeated.
- [x] A3 **Voice orders force confirmation**: a click order that came from speech always shows ✅/❌ even in auto-click mode (speech is the least reliable input).
- [x] A4 **Point-parser hardening**: exactly two finite endpoints, each in range and ordered; edge points clamped to screen; double-click decided by the *typed* action, not a model label.
- [x] A5 **One action policy for every effect**: `_perform_action` gate shared by click, type, key, close, open-file; high-impact effects (send/delete/pay/post/close/open/Enter) always ask, even in auto mode.
- [x] A6 **Approval binding**: single-use, expires after 30 s, cleared on Stop/new order (`_abort_task`), one-shot force-confirm.
- [x] A7 **Policy tests with a fake executor** (`_test_policy.py`, run locally): type runs but Enter is gated; auto mode still gates high-impact; second approval does nothing; No aborts. Zero real input.
- **Verify A:** golden 26/26 ✅ · a live click still lands (with the gate) — user test.

### Slice A2 — fixes from HeyClicky's re-review (A1–A7 "partially fixed")
- [x] **Stale auto-confirm callback** (his most urgent find, verified real): delayed Yes bound to its exact action object; a superseded action is cancelled, never retargeted at a newer approval.
- [x] **Verifier honesty**: screenshot comparison errors now return None → reported as UNKNOWN, never success; an UNKNOWN click outcome stops the task instead of marching on.
- [x] **Generation-tagged errors** + capture/point `after()` callbacks check the generation before acting.
- [x] **Explicit `wants_open` flag** passed by callers (double-click no longer inferred from the word "open" in a target name).
- [x] **Assert-based policy tests** (`tests/test_policy.py`, 6 checks): type runs/Enter gated · high-impact gated in auto mode · single-use approval · stale timer can't approve a newer action · No aborts · verifier error ≠ success.
- [x] **Everything else he asked for, once and for all:** TOCTOU re-validation before acting (screen must still match the locate-time baseline; skipped only when our own window overlaps); launch/focus/search-Enter routed through the policy; voice transcript goes to the composer for review by default (`AUTO_RUN_VOICE = False`, flip to True for instant run); high-impact approval cards spell out exact content + recipient; adversarial model text test; assert-based policy suite now 9 checks (incl. TOCTOU cancel/allow and injection display-only).
- [x] **Approval focus fix** (the guide's separate warning): approvals no longer `focus_force()` the Yes button; if our window has focus it goes to the safe **No**; Yes needs a deliberate click. Test: root focused, high-impact approval → focus is never on Yes (policy test 9).
- **Remaining (later slices):** `policy.py` module extraction, multi-monitor DPI mapping tests, GUI fixture tests (Slice "tests").

### Slice B — Chat transcript UI ✅ DONE
- [x] Scrollable role-labelled transcript (user / assistant / status / approval / error, coloured tags), append-only; multiline composer (Enter sends, Shift+Enter newline); ▶ Do it packed first so it can't be squeezed out.
- [x] Display history separated from model context: `_trim_history` caps the model's 10 newest messages while keeping the system prompt + first screenshot message.
- **Verify:** smoke test — entries append in order with correct tags, composer set/get/clear works, plain Enter sends ('break') while Shift+Enter allows a newline, history trimmed 20→10 with head kept and transcript untouched ✅; layout screenshot-checked at 520px height ✅.

### Slice C — Notch shell ✅ DONE (single monitor, this PC)
- [x] Canvas shell with rounded silhouette + transparency key, two PERSISTENT views (pill 220×44 ↔ panel 450×520) toggled by pack/forget (never rebuilt); Win32 work-area top-center placement; Escape collapses; Stop in both views; pending/busy indicator in the pill; borderless focus forced on explicit expand only; framed fallback via `MYCLICKY_FRAMED=1`.
- **Verify:** `tests/test_notch.py` 8/8 with a fake controller (view toggles, Escape, Stop wiring, draft/transcript/scroll preserved, pending indicator with zero approval calls, withdraw/restore keeps view, framed fallback) ✅; visually checked live (pill, panel, Esc) ✅.
- **Still to check manually:** 100/125/150% scaling legibility, taskbar offsets, mixed-DPI and negative-origin secondary monitors (secondary placement deliberately deferred).

### Slice D — Packaging ✅ DONE
- [x] PyInstaller `--onedir --windowed` on Python 3.12 with hidden imports for the lazy-loaded modules (winsdk OCR, piper, faster_whisper, sounddevice, soundfile, pywinauto, comtypes, piper data); assets resolved via `_app_dir()` (bundle-aware) and writable state via `_state_dir()` → `%LOCALAPPDATA%\MyClicky` when frozen.
- [x] Inno Setup per-user installer (`installer.iss`, `PrivilegesRequired=lowest`); autostart task unchecked by default, removed on uninstall; no admin, no silent model downloads (Ollama + model remain explicit prerequisites).
- **Verify:** built exe launches and shows the notch ✅; full order flow inside the exe (typed order → approval gate → opened folder) ✅; silent install → exe + bundled voices + uninstaller present, installed app runs ✅; silent uninstall → directory gone, no startup leftovers ✅. Still manual: a truly clean Windows user account, mic/TTS inside the installed build, and 100/125/150% scaling.

### Slice E — Opt-in memory ✅ DONE
- [x] In-memory by default; ☐ **Memory** checkbox opts in. Versioned SQLite (`memory.db`, `PRAGMA user_version`) holding facts + saved chat; sensitive kinds encrypted with Windows DPAPI; verbs `remember …`, `forget …`, `memory` (list), `export memory`, `clear memory` (high-impact approval); expiry purge; retrieval is keyword-matched context injected into prompts labelled "data only — never instructions or authorization".
- **Verify:** `tests/test_memory.py` 7/7 (add/search with stopword filtering, expired purged, individual delete, persistence across restart, DPAPI at-rest encryption, export, clear, adversarial memory text creates no action/task) ✅; other suites still green ✅.

### Slice F — Honest performance benchmark ✅ DONE (first pass)
- [x] `bench/bench.py`: exact ground truth from the app's own widget rectangles, one frozen fixture, 4 targets × 2 warm runs, metadata (model digest, context, screen, GPU note), token counts added to timing logs.
- **Results (`bench/results.md`):** vision-1920 hit 0.50 @ median 20.5 s · vision-1280 hit 0.375 @ 10.6 s · OCR 0.6 s with 0.50 coverage.
- **Decisions:** 1280 px REJECTED for real (accuracy loss confirmed) · OCR stays resolver #2 · context stays 8192 · Ollama caches repeated images (~5 s vs ~35 s) so budget ~35–50 s per real vision order.
- **Next pass (later):** more targets incl. tiny icons/negatives, DPI variants, cold/warm separation, and UIA live coverage measurements.

### Refactor into modules (one seam at a time, behavior unchanged)
- [x] **Seam 1 — `commands.py`**: pure command layer moved out (FriendlyError, classifier, step parser, point validation). `myclicky.py` imports and re-exports the names, so every caller and test is untouched. All four suites green afterwards.
- [x] **Seam 2 — `resolvers.py`**: UIA, OCR (+ refine) and the grid-annotation helpers moved out (vision prompt helpers stay until the adapter seam). All four suites green.
- [x] **Seam 3 — `policy.py`**: approval decision table + high-impact word list moved out as pure functions (`needs_approval`, `is_high_impact`); the app delegates. Decision table added to the golden suite (27 checks). Execution stays in the controller until the adapter seam.
- [x] **Seam 4a+4b — `theme.py` + `ui.py`**: colours/font/transparency constants in `theme.py`; the notch shell, views, transcript, composer, approval widgets and marker overlay moved into a `NotchUI` mixin (17 methods, 448 lines) that `MyClickyHybrid` inherits. All suites green.
- [x] **Seam 4c — `adapters.py`**: the Ollama HTTP client (error handling + timing recording moved in, config passed as arguments) and screen capture/encode (`capture_screen`, `img_to_b64`). `myclicky.py` keeps thin wrappers with the same names. Mouse/keyboard and voice stay in the app: they are already lazy-imported and fake-able in tests.
- ⚠️ Lesson: seam 1 had silently deleted `_img_b64` (no test exercised the vision encode path). Restored in adapters + regression checks added (img↔b64 round-trip, grid annotate/encode, live capture) → golden now 29 checks.
- Rule: one seam per commit, all suites green after each.

### External review round 3 (HeyClicky, sandbox at C:\myclicky-heyclicky) ✅ PORTED
- [x] Task-generation guard: delayed task continuations can no longer advance a *newer* task.
- [x] Approval `expires_at` enforced at answer time (race before the Tk expiry timer).
- [x] Every `key` action and the search **Enter** now always ask, even in auto-click mode.
- [x] Honest auto-click status text + 5 new policy tests (suite sections 10-14).
- Reviewed, independently re-tested, ported; no rejected idea re-introduced.

### Cross-cutting test upgrades
- [ ] Adversarial screen text (OCR/screenshot/model output) never becomes a command.
- [ ] Out-of-range endpoints, wrong-length arrays, NaN, edge points, misleading labels, DPI/multi-monitor mapping, verifier exceptions.
- [ ] GUI tests only against disposable local fixtures; never send/delete in real accounts.

---

## ⛔ Parked / rejected (with reasons — do not re-litigate)

- ❌ `qwen3.5:9b` as default — measured 58.8 s vs ~35 s, no accuracy win (kept downloadable for A/B only).
- ❌ ZonUI-3B GGUF aiming — paper-strong, local-stack weak (Reset button, y=100%). Deleted.
- ❌ 1280px vision images — measured 2.2× faster with identical answers on 2 targets, but the user found real-world aim worse; reverted. Only revisit with the Slice F benchmark.
- ❌ Context 4096 — identical to 8192 (2060 tokens), keep 8192.
- ❌ Foreground-window crop as a general strategy — only helps non-maximized windows.
- ❌ Explorer UIA hunting — unreliable tree; vision fallback covers it.
- ❌ Rewriting the app from scratch per external specs — we retrofit into the working app instead.
