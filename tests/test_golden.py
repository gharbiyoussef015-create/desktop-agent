"""Golden test set (ROADMAP Step 6) — pins the deterministic behaviors we
proved by experiment, so no future change silently breaks them.

Run from the repo root:
    .venv\\Scripts\\python.exe tests\\test_golden.py

No pytest, no GUI, no network: pure functions only.
"""
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import myclicky as mc  # noqa: E402

CHECKS = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


# --- command router: one box, verbs decide the mode -------------------------
@check("route: open Brave -> open_or_launch")
def _():
    assert mc._classify_command("open Brave")[0] == "open_or_launch"


@check("route: click search bar -> click")
def _():
    kind, arg = mc._classify_command("click search bar")
    assert kind == "click" and arg == "search bar"


@check("route: what's this -> ask")
def _():
    assert mc._classify_command("what's this")[0] == "ask"


@check("route: aim at green button -> point")
def _():
    kind, arg = mc._classify_command("aim at the green + button")
    assert kind == "point" and "green" in arg


@check("route: where is settings icon -> point")
def _():
    assert mc._classify_command("where is the settings icon")[0] == "point"


@check("route: launch VS Code -> launch")
def _():
    kind, arg = mc._classify_command("launch VS Code")
    assert kind == "launch" and arg == "VS Code"


@check("skills: local help and safe arithmetic routing")
def _():
    assert mc._classify_command("what can you do?") == ("help", "")
    assert mc._classify_command("calculate (12 + 3) * 2") == ("calculate", "(12 + 3) * 2")
    assert mc.safe_calculate("(12 + 3) * 2") == 30
    assert mc.safe_calculate("-5 + 2**3") == 3
    assert mc.safe_calculate("7 / 2") == 3.5


@check("skills: arithmetic rejects commands and unsafe inputs")
def _():
    for text in ("__import__('os').system('calc')", "1/0", "2**1000", "1e100", "True", "x+2"):
        try:
            mc.safe_calculate(text)
            raise AssertionError("unsafe expression accepted: " + text)
        except mc.FriendlyError:
            pass


@check("route: dm flow parses name/app/text")
def _():
    kind, arg = mc._classify_command("dm omar jbeli on Instagram: hi omar")
    assert kind == "flow" and arg == ("dm", "omar jbeli", "Instagram", "hi omar")


@check("route: multi-step -> task")
def _():
    assert mc._classify_command("open brave;click search bar; type wassup")[0] == "task"


@check("route: show me what's on screen -> ask (not point)")
def _():
    assert mc._classify_command("show me what's on screen")[0] == "ask"


# --- task parser ------------------------------------------------------------
@check("task: verbs parse")
def _():
    app = mc.MyClickyHybrid.__new__(mc.MyClickyHybrid)
    assert app._parse_task("open Brave; click search bar; type wassup") == [
        ("open", "Brave"), ("click", "search bar"), ("type", "wassup")]


@check("task: no verb = click target")
def _():
    app = mc.MyClickyHybrid.__new__(mc.MyClickyHybrid)
    assert app._parse_task("the yellow folder icon") == [("click", "the yellow folder icon")]


@check("task: wait capped at 15s")
def _():
    app = mc.MyClickyHybrid.__new__(mc.MyClickyHybrid)
    assert app._parse_task("wait 99") == [("wait", 15.0)]


@check("task: 'then' separator + go to/aim aliases")
def _():
    app = mc.MyClickyHybrid.__new__(mc.MyClickyHybrid)
    assert app._parse_task("aim at the plus then go to Discord") == [
        ("point", "the plus"), ("launch", "Discord")]


# --- known paths and apps ---------------------------------------------------
@check("path: my-clicky folder resolves on Desktop")
def _():
    p = mc._find_known_path("my-clicky folder")
    assert p and Path(p).name == "my-clicky" and Path(p).is_dir()


@check("path: educational platform resolves")
def _():
    p = mc._find_known_path("educational platform")
    assert p and "educational-platform" in p.lower()


@check("app: Brave found, fake app not")
def _():
    assert mc._find_app("Brave") is not None
    assert mc._find_app("definitely not an app xyz") is None


@check("app: Calculator routes to launch and matches registered package")
def _():
    from unittest.mock import patch

    app_id = "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App"
    with patch.object(mc, "_installed_shell_apps", return_value=[("Calculator", app_id)]), \
         patch.object(mc.Path, "rglob", return_value=[]):
        assert mc._classify_command("launch Calculator") == ("launch", "Calculator")
        assert mc._find_packaged_app("calculator") == ("packaged", "shell:AppsFolder\\" + app_id)
        assert mc._find_app("Calculator") == ("packaged", "shell:AppsFolder\\" + app_id)
        assert mc._find_packaged_app("Calculator & notepad") is None
    assert "calculatorapp" in mc._app_stems_for_query("Calculator")


@check("app: ambiguous or unsafe package identifiers never launch")
def _():
    from unittest.mock import patch

    apps = [("Calculator", "Vendor.One_abc123!App"),
            ("Calculator", "Vendor.Two_abc123!App")]
    with patch.object(mc, "_installed_shell_apps", return_value=apps):
        try:
            mc._find_packaged_app("Calculator")
            raise AssertionError("ambiguous app name accepted")
        except mc.FriendlyError:
            pass
    with patch.object(mc, "_installed_shell_apps",
                      return_value=[("Calculator", "Vendor.App_abc123!App & calc.exe")]):
        assert mc._find_packaged_app("Calculator") is None


@check("app: ambiguous shortcuts fail closed; duplicates can match")
def _():
    from unittest.mock import patch

    paths = [Path(r"C:\Apps\Alpha.lnk"), Path(r"C:\Other\Alpine.lnk")]
    with patch.object(mc, "_shortcut_identity", side_effect=[("first", "", ""), ("second", "", "")]):
        try:
            mc._choose_shortcut("Al", paths)
            raise AssertionError("ambiguous shortcuts were accepted")
        except mc.FriendlyError as error:
            assert "Alpha" in str(error) and "Alpine" in str(error)
    with patch.object(mc, "_shortcut_identity", return_value=("same", "", "")):
        assert mc._choose_shortcut("Alpha", paths)[0] == "shortcut"
    with patch.object(mc, "_shortcut_identity", return_value=None):
        try:
            mc._choose_shortcut("Alpha", paths)
            raise AssertionError("unknown destinations were accepted")
        except mc.FriendlyError:
            pass


@check("app: exact names win; ambiguous partial names do not launch")
def _():
    from unittest.mock import patch

    paths = [Path(r"C:\Apps\Paint.lnk"), Path(r"C:\Apps\Paint Pro.lnk"),
             Path(r"C:\Apps\Paint Plus.lnk")]
    with patch.object(mc.Path, "is_dir", return_value=True), \
         patch.object(mc.Path, "rglob", return_value=paths), \
         patch.object(mc, "_installed_shell_apps", return_value=[]), \
         patch.object(mc, "_shortcut_identity", side_effect=lambda p: (str(p), "", "")):
        assert mc._find_app("Paint") == ("shortcut", str(paths[0]))
        try:
            mc._find_app("Pain")
            raise AssertionError("ambiguous partial name was accepted")
        except mc.FriendlyError as error:
            assert "Paint" in str(error)


@check("app: packaged launch uses only resolved Windows identifier")
def _():
    from unittest.mock import patch

    target = "shell:AppsFolder\\Microsoft.WindowsCalculator_8wekyb3d8bbwe!App"
    with patch.object(mc, "_focus_existing_window", return_value=None), \
         patch.object(mc, "_find_app", return_value=("packaged", target)), \
         patch.object(mc.os, "startfile") as startfile, \
         patch.object(mc.subprocess, "Popen") as popen:
        assert "launched" in mc._launch_app("Calculator")
        startfile.assert_called_once_with(target)
        popen.assert_not_called()


@check("app: Brave launch dispatch and Calculator focus stay intact")
def _():
    from unittest.mock import patch

    found = mc._find_app("Brave")
    assert found is not None
    with patch.object(mc, "_focus_existing_window", return_value=None), \
         patch.object(mc.os, "startfile") as startfile, \
         patch.object(mc.subprocess, "Popen") as popen:
        assert "launched" in mc._launch_app("Brave")
        if found[0] == "exe":
            popen.assert_called_once_with([found[1]], close_fds=True)
            startfile.assert_not_called()
        else:
            startfile.assert_called_once_with(found[1])
            popen.assert_not_called()
    with patch.object(mc, "_focus_existing_window", return_value="Calculator"), \
         patch.object(mc, "_find_app") as finder:
        assert "focused" in mc._launch_app("Calculator")
        finder.assert_not_called()


# --- coordinate validation (Step 2) ----------------------------------------
@check("coords: normal point accepted")
def _():
    x, y, _l = mc._parse_point_answer('{"x": 500, "y": 250}', "t")
    assert abs(x - 0.5) < 1e-9 and abs(y - 0.25) < 1e-9


@check("coords: bounding box -> midpoint")
def _():
    x, y, _l = mc._parse_point_answer('{"x": [352, 734], "y": [729, 804]}', "t")
    assert abs(x - 0.543) < 1e-9 and abs(y - 0.7665) < 1e-9


@check("coords: boolean rejected")
def _():
    try:
        mc._parse_point_answer('{"x": true, "y": 250}', "t")
        raise AssertionError("boolean was accepted")
    except mc.FriendlyError:
        pass


@check("coords: NaN rejected")
def _():
    try:
        mc._parse_point_answer('{"x": NaN, "y": 250}', "t")
        raise AssertionError("NaN was accepted")
    except mc.FriendlyError:
        pass


@check("coords: out of range rejected (not clamped)")
def _():
    try:
        mc._parse_point_answer('{"x": 1500, "y": 250}', "t")
        raise AssertionError("out-of-range was accepted")
    except mc.FriendlyError:
        pass


@check("coords: box with 3 endpoints rejected")
def _():
    try:
        mc._parse_point_answer('{"x": [100, 200, 300], "y": 250}', "t")
        raise AssertionError("3-endpoint box was accepted")
    except mc.FriendlyError:
        pass


@check("coords: unordered box rejected")
def _():
    try:
        mc._parse_point_answer('{"x": [734, 352], "y": 250}', "t")
        raise AssertionError("unordered box was accepted")
    except mc.FriendlyError:
        pass


@check("coords: box endpoint out of range rejected")
def _():
    try:
        mc._parse_point_answer('{"x": [352, 1200], "y": 250}', "t")
        raise AssertionError("out-of-range box endpoint was accepted")
    except mc.FriendlyError:
        pass


@check("coords: garbage rejected with friendly error")
def _():
    try:
        mc._parse_point_answer("no json at all", "t")
        raise AssertionError("garbage was accepted")
    except mc.FriendlyError:
        pass


@check("recognition: duplicate labels fall back instead of guessing")
def _():
    from resolvers import _unique_location

    first = (100, 0.25, 0.25, "Search")
    duplicate = (100, 0.252, 0.25, "Search")
    other = (100, 0.75, 0.25, "Search")
    assert _unique_location([first, duplicate], 1000, 1000) == (0.25, 0.25, "Search")
    assert _unique_location([first, other], 1000, 1000) is None
    assert _unique_location([first, (85, 0.75, 0.25, "Search settings")], 1000, 1000) == (0.25, 0.25, "Search")
    assert _unique_location([], 1000, 1000) is None


@check("recognition: UIA ambiguous controls never select the first")
def _():
    import types
    from unittest.mock import patch
    import resolvers

    class Control:
        def __init__(self, x):
            self.element_info = types.SimpleNamespace(name="Search", control_type="Button")
            self.x = x
        def children(self):
            return []
        def rectangle(self):
            return types.SimpleNamespace(left=self.x, top=10, right=self.x + 40, bottom=40)

    class Window:
        handle = 123
        def window_text(self): return "Fixture"
        def class_name(self): return "FixtureClass"
        def children(self): return [Control(100), Control(500)]

    desktop = types.SimpleNamespace(windows=lambda: [Window()])
    fake_uia = types.SimpleNamespace(Desktop=lambda **kwargs: desktop)
    windll = types.SimpleNamespace(user32=types.SimpleNamespace(GetForegroundWindow=lambda: 123))
    with patch.dict(sys.modules, {"pywinauto": fake_uia}), \
         patch.object(resolvers.ctypes, "windll", windll):
        assert resolvers._uia_locate("Search button", 1000, 800) is None


@check("vision helpers: img->b64 roundtrip, grid annotate, grid b64")
def _():
    import base64
    import io

    from PIL import Image

    img = Image.new("RGB", (320, 200), "white")
    b64 = mc._img_b64(img)
    back = Image.open(io.BytesIO(base64.b64decode(b64)))
    assert back.size == (320, 200), back.size
    grid = mc.annotate_grid(img)
    assert grid.size == (320, 200)
    grid_b64 = mc.make_grid_b64(b64)
    assert Image.open(io.BytesIO(base64.b64decode(grid_b64))).size == (320, 200)


@check("adapters: capture returns image + original size")
def _():
    from adapters import capture_screen

    img, size = capture_screen(max_width=400)
    assert img.width <= 400 and size[0] >= 400, (img.size, size)


@check("policy: approval decision table")
def _():
    from policy import needs_approval
    assert needs_approval(confirm_on=True, is_click=True)          # confirm + click
    assert not needs_approval(confirm_on=False, is_click=True)     # auto mode: ordinary click
    assert needs_approval(confirm_on=False, high_impact=True)      # auto + risky
    assert needs_approval(confirm_on=False, force_confirm=True)    # forced one-shot
    assert not needs_approval(confirm_on=False, is_effect=True)    # auto typing
    assert needs_approval(confirm_on=True, is_effect=True)         # confirm + effect
    from policy import is_high_impact
    assert is_high_impact("send message") and not is_high_impact("open folder")


@check("normalize: display name -> core token")
def _():
    assert mc._normalize_name("Visual Studio Code!") == "visualstudiocode"


def main():
    passed, failed = 0, []
    times = []
    for name, fn in CHECKS:
        t0 = time.perf_counter()
        try:
            fn()
            ok = True
        except Exception as exc:
            ok = False
            failed.append((name, exc))
        ms = (time.perf_counter() - t0) * 1000
        times.append(ms)
        passed += ok
        print("{} {:52s} {:7.1f} ms".format("PASS" if ok else "FAIL", name, ms))
    print("\n{}/{} passed | median {:.1f} ms".format(
        passed, len(CHECKS), statistics.median(times)))
    for name, exc in failed:
        print("  FAILED:", name, "->", exc)
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
