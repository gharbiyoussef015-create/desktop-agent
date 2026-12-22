"""Policy tests with a FAKE executor - zero real mouse/keyboard.

Assert-based (A7): a failed assertion exits non-zero.
Covers: type runs but Enter is gated, high-impact gated even in auto mode,
approval is single-use, a STALE auto-confirm timer cannot approve a newer
action, No aborts, and the verifier never reports success when it errors.
"""
import importlib.util
import sys
import time
import tkinter as tk
import types
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
APP = Path(__file__).resolve().parent.parent / "myclicky.py"
spec = importlib.util.spec_from_file_location("hybrid", str(APP))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

calls = []
fake = types.ModuleType("pyautogui")
fake.FAILSAFE = True
fake.typewrite = lambda text, interval=0: calls.append(("typewrite", text))
fake.press = lambda k: calls.append(("press", k))
fake.hotkey = lambda *ks: calls.append(("hotkey", ks))
fake.click = lambda x, y: calls.append(("click", x, y))
fake.doubleClick = lambda x, y: calls.append(("doubleClick", x, y))
sys.modules["pyautogui"] = fake


def pump(root, seconds):
    end = time.time() + seconds
    while time.time() < end:
        root.update()
        time.sleep(0.02)


root = tk.Tk()
app = mod.MyClickyHybrid(root)
pump(root, 0.3)
app.screen_size = (1920, 1080)

# 1) type runs, Enter is gated
app._begin_task([("type", "hello"), ("key", "enter")])
pump(root, 1.2)
assert ("typewrite", "hello") in calls, calls
assert ("press", "enter") not in calls, "Enter ran without approval!"
assert app.pending_action is not None and app.pending_action["label"] == "press enter"
app._answer_click_confirm(True)
pump(root, 1.0)
assert ("press", "enter") in calls, calls
print("1) PASS type runs, Enter gated until approved")

# 2) high-impact click gated even in auto mode
calls.clear()
app.confirm_var.set(False)
ran = []
app._perform_action("send message button", lambda: ran.append("sent"), point=None, high_impact=True)
pump(root, 0.5)
assert ran == [], "high-impact action ran in auto mode!"
app._answer_click_confirm(True)
pump(root, 0.3)
assert ran == ["sent"], ran
print("2) PASS high-impact gated in auto mode, runs once approved")

# 3) approval is single-use
app._answer_click_confirm(True)
pump(root, 0.2)
assert ran == ["sent"], ran
print("3) PASS second approval does nothing")

# 4) a STALE auto-confirm timer (700ms window) cannot approve a NEWER action
calls.clear()
ran_auto, ran_manual = [], []
app.confirm_var.set(False)
app._perform_action("auto action", lambda: ran_auto.append(1), point=(0.5, 0.5))  # 700ms timer
app._perform_action("manual high-impact", lambda: ran_manual.append(1),
                    point=None, high_impact=True)   # arrives BEFORE the timer fires
pump(root, 1.2)
assert ran_auto == [], ran_auto           # superseded -> cancelled, not retargeted
assert ran_manual == [], ran_manual       # stale timer must NOT approve this
app._answer_click_confirm(True)           # the real, deliberate approval
pump(root, 0.3)
assert ran_manual == [1], ran_manual
print("4) PASS stale callback cannot approve a newer action")

# 5) No cancels and aborts the task
calls.clear()
app._begin_task([("key", "enter")])
pump(root, 0.8)
app._answer_click_confirm(False)
pump(root, 0.3)
assert calls == [], calls
assert app.task_running is False
print("5) PASS No -> nothing runs, task aborted")

# 6) verifier never reports success when it errors
assert app._region_changed(object(), object(), (0, 0, 10, 10)) is None
print("6) PASS verifier error -> None (unknown), never True")

print("\nALL POLICY TESTS PASSED (fake executor only, zero real input)")
root.destroy()
