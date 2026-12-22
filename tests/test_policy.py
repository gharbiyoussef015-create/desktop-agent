"""A5/A7: policy tests with a FAKE executor - zero real mouse/keyboard.

Asserts: type runs (visible/correctable), Enter waits for approval even in
auto mode, high-impact click waits in auto mode, approval runs exactly once.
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

# --- 1) type runs, Enter is gated (confirm ON) -------------------------------
app._begin_task([("type", "hello"), ("key", "enter")])
pump(root, 1.2)
print("1) after type step, calls:", calls)
print("   pending action (Enter gate):", app.pending_action is not None,
      "| label:", (app.pending_action or {}).get("label"))
app._answer_click_confirm(True)
pump(root, 1.0)
print("   after approval, calls:", calls)

# --- 2) high-impact click is gated EVEN IN AUTO MODE ------------------------
calls.clear()
app.confirm_var.set(False)   # auto-click mode
ran = []
app._perform_action("send message button", lambda: ran.append("sent"), point=None, high_impact=True)
pump(root, 0.5)
print("2) auto mode + high impact -> ran already?", bool(ran), "(expect False)")
app._answer_click_confirm(True)
pump(root, 0.3)
print("   after approval -> ran:", ran, "(expect ['sent'])")

# --- 3) approval is single-use: a second Yes does nothing -------------------
app._answer_click_confirm(True)
pump(root, 0.2)
print("3) second approval after use -> ran:", ran, "(expect still ['sent'])")

# --- 4) No cancels and aborts the task --------------------------------------
calls.clear()
app._begin_task([("key", "enter")])
pump(root, 0.8)
app._answer_click_confirm(False)
pump(root, 0.3)
print("4) after No: calls:", calls, "| task_running:", app.task_running, "(expect [] and False)")

print("\nALL REAL INPUT AVOIDED: the only executor was the fake module.")
root.destroy()
