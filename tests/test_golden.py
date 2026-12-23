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
    assert not needs_approval(confirm_on=False, is_click=True)     # auto click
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
