"""Pure command layer: classify orders, parse steps, validate coordinates.

No GUI, no disk, no model calls - safe to import anywhere and easy to test.
(First seam of the modular refactor; myclicky.py re-exports these names so
existing callers and tests keep working unchanged.)
"""
import ast
import json
import math
import operator
import re


class FriendlyError(Exception):
    """An error whose message is already written for a human to read."""


def _normalize_name(text):
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def _classify_command(text):
    """Decide what a typed command means. Returns (kind, arg).

    kinds: "task" (multi-step / type / wait - hand the whole text to the
    task runner), "launch" (open by name via Windows), "open_or_launch"
    (open/go to: route decides by whether the target is a known app),
    "point", "click", "ask" (describe/follow-up about the screen).
    """
    t = (text or "").strip()
    if not t:
        return ("ask", t)

    # Multi-step: separated by ';', newline or 'then' -> task runner
    parts = [p for p in re.split(r";|\n|\s+then\s+", t, flags=re.IGNORECASE) if p.strip()]
    if len(parts) > 1:
        return ("task", t)

    low = t.lower()

    if re.fullmatch(r"(?:help|what can you do)[?.!\s]*", low):
        return ("help", "")
    m = re.fullmatch(r"(?:calculate|compute)\s+(.+)", t, flags=re.IGNORECASE | re.DOTALL)
    if m:
        return ("calculate", m.group(1).strip())

    # Describe / ask FIRST for the ambiguous "show me what..." phrasing
    if re.match(r"(explain|describe|what|what's|whats|tell me|look at)\b", low):
        return ("ask", t)
    if re.match(r"show me (what|this|the screen|my screen|what's on)\b", low):
        return ("ask", t)

    # Guided social flows (supervised): 'dm <name> on <app>: <text>' or
    # 'send <name> a message on <app> saying <text>'
    m = re.match(r"(?:dm|message)\s+(.+?)\s+on\s+([\w .-]+?)\s*[:\u2014]\s*(.+)",
                 t, flags=re.IGNORECASE | re.DOTALL)
    if m:
        return ("flow", ("dm", m.group(1).strip(), m.group(2).strip(), m.group(3).strip()))
    m = re.match(r"send\s+(.+?)\s+a\s+(?:dm|message)\s+on\s+([\w .-]+?)"
                 r"(?:\s+(?:saying|that says)\s+(.+))?$", t, flags=re.IGNORECASE | re.DOTALL)
    if m:
        return ("flow", ("dm", m.group(1).strip(), m.group(2).strip(), (m.group(3) or "").strip()))

    m = re.match(r"(?:search(?: the web| online| google)?(?: for)?|google(?: for)?|look up)\b[\s:]*(.+)",
                 t, flags=re.IGNORECASE | re.DOTALL)
    if m:
        return ("search", m.group(1).strip())

    m = re.match(r"(close|quit|exit)\b[\s:]*(.+)", t, flags=re.IGNORECASE | re.DOTALL)
    if m:
        return ("close", m.group(2).strip())

    m = re.match(r"(?:focus|switch to)\b[\s:]*(.+)", t, flags=re.IGNORECASE | re.DOTALL) or \
        re.match(r"bring\b[\s:]*(.+?)\s+to (?:front|foreground)\s*$", t, flags=re.IGNORECASE | re.DOTALL)
    if m:
        return ("focus", m.group(1).strip())

    m = re.match(r"(launch|run|open|go to)\b[\s:]*(.+)", t, flags=re.IGNORECASE | re.DOTALL)
    if m:
        verb = re.sub(r"\s+", " ", m.group(1).lower())
        target = m.group(2).strip()
        if verb in ("launch", "run"):
            return ("launch", target)
        return ("open_or_launch", (verb, target))

    m = re.match(r"(?:aim(?: at)?|point(?: at)?|locate|find|show me)\b[\s:]*(.+)",
                 t, flags=re.IGNORECASE | re.DOTALL)
    if m:
        return ("point", m.group(1).strip())

    m = re.match(r"(?:click|tap|press|hit)\b[\s:]*(.+)", t, flags=re.IGNORECASE | re.DOTALL)
    if m:
        return ("click", m.group(1).strip())

    m = re.match(r"where(?: is|'\s*s| is)\b[\s:]*(.+)", t, flags=re.IGNORECASE | re.DOTALL)
    if m:
        return ("point", m.group(1).strip())

    if re.match(r"(type|wait)\b", low):
        return ("task", t)   # single-step tasks still go through the runner

    return ("ask", t)        # anything else: a question about the screen


def safe_calculate(expression):
    """Evaluate small arithmetic expressions only, without eval or code execution."""
    text = (expression or "").strip()
    if not text or len(text) > 80:
        raise FriendlyError("Please provide a short arithmetic expression, e.g. calculate (12 + 3) * 2.")
    try:
        tree = ast.parse(text, mode="eval")
    except (SyntaxError, ValueError):
        raise FriendlyError("I couldn't read that calculation. Use numbers and +, -, *, /, %, or **.") from None
    if sum(1 for _ in ast.walk(tree)) > 40:
        raise FriendlyError("That calculation is too complex. Please make it shorter.")
    binary = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
              ast.Div: operator.truediv, ast.Mod: operator.mod, ast.Pow: operator.pow}
    unary = {ast.UAdd: operator.pos, ast.USub: operator.neg}

    def read(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            value = node.value
        elif isinstance(node, ast.UnaryOp) and type(node.op) in unary:
            value = unary[type(node.op)](read(node.operand))
        elif isinstance(node, ast.BinOp) and type(node.op) in binary:
            left, right = read(node.left), read(node.right)
            if isinstance(node.op, ast.Pow) and (int(right) != right or not 0 <= right <= 10):
                raise FriendlyError("Use a whole-number exponent between 0 and 10.")
            try:
                value = binary[type(node.op)](left, right)
            except ZeroDivisionError:
                raise FriendlyError("I can't divide by zero.") from None
            except (ArithmeticError, ValueError):
                raise FriendlyError("I couldn't calculate that safely.") from None
        else:
            raise FriendlyError("I can calculate numbers, not names, functions, or commands.")
        if not isinstance(value, (int, float)) or not math.isfinite(value) or abs(value) > 1e12:
            raise FriendlyError("That number is too large or isn't finite.")
        return value

    return read(tree.body)


def _parse_point_answer(answer, target):
    """Parse {"x":..., "y":..., "label":...} with strict validation.

    x/y may be a single number OR a [min, max] bounding box (real model
    behavior: {"x": [352, 734], "y": [729, 804]} -> midpoint). Rejects
    booleans, NaN/infinity, non-numeric and out-of-range values instead of
    silently clamping them - a wrong-but-plausible point must never be
    dressed up as a valid one.
    """

    def _center(value):
        if isinstance(value, bool) or value is None:
            raise ValueError("boolean/empty coordinate")
        if isinstance(value, (list, tuple)):
            # A box must be exactly [min, max]: two endpoints, ordered,
            # finite and each in range (Step A4 hardening).
            if len(value) != 2 or any(isinstance(v, bool) or v is None for v in value):
                raise ValueError("invalid box coordinate")
            lo, hi = float(value[0]), float(value[1])
            if not (math.isfinite(lo) and math.isfinite(hi)):
                raise ValueError("non-finite coordinate")
            if not (0.0 <= lo <= 1000.0 and 0.0 <= hi <= 1000.0) or lo > hi:
                raise ValueError("box endpoints out of range or unordered")
            return (lo + hi) / 2
        num = float(value)
        if not math.isfinite(num):
            raise ValueError("non-finite coordinate")
        return num

    for chunk in reversed(re.findall(r"\{.*?\}", answer, flags=re.DOTALL)):
        try:
            data = json.loads(chunk)
            x = _center(data["x"])
            y = _center(data["y"])
            if not (0.0 <= x <= 1000.0 and 0.0 <= y <= 1000.0):
                continue   # out of range: reject this chunk, try the next
            label = str(data.get("label") or target)[:40]
            return x / 1000.0, y / 1000.0, label
        except Exception:
            continue
    raise FriendlyError(
        "The model did not return usable coordinates (local vision models "
        "are approximate at this). Try rephrasing the target, e.g. "
        "'the blue Capture button in the bottom-right window'.\n\n"
        "Raw reply was:\n{}".format(answer[:300])
    )


def parse_task(text):
    """Parse 'open X; wait 2; click Y then type hello' into [(action, arg)].

    Verbs: click / open / point <target> · wait <seconds> · type <text> ·
    key <ctrl+c> · launch/close/focus/search. A part with no verb is treated
    as a click target.
    """
    parts = []
    for chunk in re.split(r";|\n", text):
        for sub in re.split(r"\s+then\s+", chunk, flags=re.IGNORECASE):
            sub = sub.strip().strip(".")
            if sub:
                parts.append(sub)

    steps = []
    for part in parts:
        m = re.match(r"(click|open|point|wait|type|key|launch|run|go to|aim(?: at)?|show me|close|quit|focus|search)\b[\s:]*(.*)", part,
                     flags=re.IGNORECASE | re.DOTALL)
        action = m.group(1).lower() if m else "click"
        if action == "run" or action == "go to":
            action = "launch"
        elif action == "quit":
            action = "close"
        elif action.startswith("aim") or action == "show me":
            action = "point"
        arg = (m.group(2) if m else part).strip()
        if action in ("click", "open", "point", "launch", "close", "focus", "search") and not arg:
            raise FriendlyError("Step '{}' needs a target, e.g. 'click the blue button'.".format(part))
        if action == "wait":
            num = re.search(r"[\d.]+", arg)
            arg = max(0.0, min(15.0, float(num.group(0)))) if num else 1.0
        elif action == "type":
            arg = arg.strip("'\"")
            if not arg:
                raise FriendlyError("A 'type' step needs text, e.g. \"type hello\".")
        elif action == "key":
            if not arg:
                raise FriendlyError("A 'key' step needs keys, e.g. 'key ctrl+c'.")
        steps.append((action, arg))

    if not steps:
        raise FriendlyError("No steps found. Example: open my-clicky folder; wait 2; click its Capture button")
    return steps
