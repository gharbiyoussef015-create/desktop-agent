"""Slice C acceptance: notch shell (presentation only).

Fake controller, no real desktop actions. Asserts:
- starts collapsed; expand/collapse toggles mapped views (never rebuilt)
- Escape collapses
- Stop exists in BOTH views and calls stop_all
- draft, transcript and scroll position survive view changes
- pending approval shows an indicator and view changes NEVER approve
- withdraw/restore (capture hide) keeps the same view
- the framed fallback builds too
"""
import importlib.util
import os
import subprocess
import sys
import time
import tkinter as tk
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "myclicky.py"
spec = importlib.util.spec_from_file_location("hybrid", str(APP))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def pump(root, seconds):
    end = time.time() + seconds
    while time.time() < end:
        root.update()
        time.sleep(0.02)


root = tk.Tk()
app = mod.MyClickyHybrid(root)
pump(root, 0.4)

# 1) starts collapsed
assert app.view == "collapsed", app.view
assert app.pill.winfo_ismapped() and not app.panel.winfo_ismapped()
print("1) PASS starts collapsed (pill visible, panel hidden)")

# 2) expand / collapse, same widget objects (never rebuilt)
answer_widget = app.answer
app._set_view("expanded")
pump(root, 0.2)
assert app.view == "expanded"
assert app.panel.winfo_ismapped() and not app.pill.winfo_ismapped()
assert app.answer is answer_widget, "transcript widget was rebuilt!"
app._set_view("collapsed")
pump(root, 0.2)
assert app.pill.winfo_ismapped() and not app.panel.winfo_ismapped()
print("2) PASS expand/collapse toggles views; widgets persist")

# Explicit expansion requests keyboard focus, without approving an action.
from unittest.mock import patch
with patch.object(mod, "_bring_to_front") as bring_forward:
    app._set_view("expanded", focus_composer=True)
    assert bring_forward.call_count == 1, "composer focus skipped foreground helper"
    assert app.pending_action is None
app._set_view("collapsed")
print("2b) PASS explicit expansion reaches foreground focus helper")

# 3) Escape collapses
app._set_view("expanded")
pump(root, 0.2)
root.event_generate("<Escape>")
pump(root, 0.2)
assert app.view == "collapsed", app.view
print("3) PASS Escape collapses")

# 4) Stop exists in BOTH views and is wired to stop_all
assert "stop_all" in str(app.pill_stop.cget("command")), app.pill_stop.cget("command")
assert "stop_all" in str(app.stop_btn.cget("command")), app.stop_btn.cget("command")
print("4) PASS Stop present and wired in both views")

# 5) draft + transcript + scroll position survive view changes
app._input_set("draft in progress")
app._append("user", "line1")
for i in range(40):
    app._append("status", f"line{i}")
pump(root, 0.2)
app.answer.see("end")
pump(root, 0.2)
before_scroll = app.answer.yview()[0]
app._set_view("collapsed")
pump(root, 0.2)
app._set_view("expanded")
pump(root, 0.2)
assert app._input_text() == "draft in progress", app._input_text()
assert "line39" in app.answer.get("1.0", "end")
after_scroll = app.answer.yview()[0]
assert abs(after_scroll - before_scroll) < 0.05, (before_scroll, after_scroll)
print("5) PASS draft, transcript and scroll position preserved")

# Reading older chat must not jump to the bottom when a new status arrives.
app.answer.yview_moveto(0.15)
pump(root, 0.2)
reading_at = app.answer.yview()[0]
app._append("status", "new background update")
pump(root, 0.2)
assert abs(app.answer.yview()[0] - reading_at) < 0.05
print("5b) PASS new status preserves scroll while reading history")

# Long status and action labels must not squeeze out Stop or approval buttons.
app.status.configure(text="Very long progress status " * 12)
app.confirm_label.configure(text="Very long approval target " * 12)
pump(root, 0.2)
assert app.stop_btn.winfo_width() > 25, app.stop_btn.winfo_width()
assert app.confirm_yes_btn.winfo_width() > 25, app.confirm_yes_btn.winfo_width()
assert app.confirm_no_btn.winfo_width() > 25, app.confirm_no_btn.winfo_width()
print("5c) PASS Stop and approval controls retain space")

# 6) pending approval -> indicator, and view changes never approve/cancel
approved = []
app._answer_action = lambda *a: approved.append(a)
app.pending_action = {"label": "send button", "run": lambda: None, "region": None}
app._update_indicator()
assert "approval" in app.pill_indicator.cget("text")
app._set_view("collapsed")
app._set_view("expanded")
app._set_view("collapsed")
pump(root, 0.2)
assert approved == [], "view change triggered an approval!"
assert app.pending_action is not None, "view change consumed the approval!"
print("6) PASS pending indicator shown; view changes never approve")

# 7) capture hide/restore keeps the view
app._set_view("expanded")
pump(root, 0.2)
root.withdraw()
app._show_window()
pump(root, 0.2)
assert app.view == "expanded", app.view
print("7) PASS withdraw/restore keeps the view")

app.pending_action = None
app.stop_all = mod.MyClickyHybrid.stop_all.__get__(app)

# A stopped delayed capture must not run or leave the notch hidden.
from unittest.mock import patch
with patch.object(mod, "screenshot_as_base64") as capture:
    app.capture()
    assert root.state() == "withdrawn"
    app.stop_all()
    pump(root, 0.5)
    capture.assert_not_called()
    assert root.state() != "withdrawn", "Stop left the notch hidden"
print("8) PASS Stop cancels delayed capture and restores notch")

# The same restoration applies when a pending locate is stopped.
with patch.object(mod, "screenshot_image") as capture:
    app.point_at("point", target_override="example button")
    assert root.state() == "withdrawn"
    app.stop_all()
    pump(root, 0.5)
    capture.assert_not_called()
    assert root.state() != "withdrawn", "Stop left the notch hidden"
print("9) PASS Stop cancels delayed locate and restores notch")
root.destroy()

# 8) framed fallback builds cleanly (subprocess with MYCLICKY_FRAMED=1)
probe = (
    "import importlib.util, tkinter as tk\n"
    f"spec = importlib.util.spec_from_file_location('h', r'{APP}')\n"
    "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
    "root = tk.Tk(); app = m.MyClickyHybrid(root)\n"
    "assert app._borderless is False\n"
    "assert app.view == 'collapsed'\n"
    "app._set_view('expanded'); root.update(); app._set_view('collapsed')\n"
    "root.destroy(); print('framed fallback ok')\n"
)
env = dict(os.environ, MYCLICKY_FRAMED="1")
r = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True,
                   env=env, timeout=120)
assert r.returncode == 0, r.stderr[-800:]
assert "framed fallback ok" in r.stdout, r.stdout
print("10) PASS framed fallback builds and toggles")

print("\nALL NOTCH TESTS PASSED")
