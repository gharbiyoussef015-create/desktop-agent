"""Deterministic resolvers: find a target on screen WITHOUT a vision model.

Chain order used by the app: UI Automation (control names) -> OCR
(on-screen text) -> vision (elsewhere). Also hosts the grid-annotation
helpers used to prepare screenshots for the vision fallback.

No GUI, no app state: pure functions of (target, screenshot).
"""
import base64
import ctypes
import io
import re
import time
from ctypes import wintypes

from PIL import Image, ImageDraw, ImageFont

from commands import _normalize_name


def annotate_grid(img):
    """Draw a labelled 0-1000 coordinate grid over a screenshot copy.

    Why: local VLMs are bad at *estimating* abstract numbers (they kept
    guessing x=540 for a button centered near x=350), but good at *reading*
    numbers. So we print the numbers on the image and let it read them.
    """
    out = img.convert("RGB")
    draw = ImageDraw.Draw(out)
    w, h = out.size
    try:
        font = ImageFont.truetype("arial.ttf", size=max(18, w // 70))
    except Exception:
        font = ImageFont.load_default(size=max(18, w // 70))
    for i in range(11):
        gx = int(i * w / 10)
        gy = int(i * h / 10)
        draw.line([(gx, 0), (gx, h)], fill=(255, 255, 0), width=2)
        draw.line([(0, gy), (w, gy)], fill=(255, 255, 0), width=2)
        draw.rectangle([gx + 2, 2, gx + 64, 34], fill=(0, 0, 0))
        draw.text((gx + 4, 4), str(i * 100), fill=(255, 255, 0), font=font)
        draw.rectangle([2, gy + 2, 64, gy + 34], fill=(0, 0, 0))
        draw.text((4, gy + 4), str(i * 100), fill=(255, 255, 0), font=font)
    return out


def make_grid_b64(clean_b64):
    """Decode a clean screenshot, draw the grid on it, re-encode."""
    raw = base64.b64decode(clean_b64)
    img = Image.open(io.BytesIO(raw))
    grid = annotate_grid(img)
    buf = io.BytesIO()
    grid.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _unique_location(candidates, width, height):
    """Return a strong unique location, not an arbitrary tied occurrence.

    Candidates are (score, x_fraction, y_fraction, label). Near-identical
    rectangles from different accessibility/OCR providers count as one.
    """
    if not candidates or width <= 0 or height <= 0:
        return None
    best = max(candidates, key=lambda candidate: candidate[0])
    for score, x, y, _label in candidates:
        if score >= best[0] - 2 and (
            abs(x - best[1]) * width > 16 or abs(y - best[2]) * height > 16
        ):
            return None
    return (best[1], best[2], best[3][:40])


def _uia_locate(target, screen_w, screen_h):
    """Resolve a target via Windows UI Automation. (x_frac, y_frac, label)|None

    First resolver in the chain (before any vision model): walk visible
    top-level windows (foreground first, skipping our own window), fuzzy-
    match control names, return the exact rectangle center. Time/node
    capped so a huge browser tree can't hang a click.
    """
    try:
        from pywinauto import Desktop
    except Exception:
        return None

    generic = {"the", "a", "an", "button", "box", "field", "icon", "menu",
               "item", "link", "text", "in", "on", "at", "my-clicky", "hybrid", "window"}
    qtokens = [t for t in re.split(r"[^a-z0-9]+", (target or "").lower())
               if t and t not in generic]
    if not qtokens:
        return None
    qcore = "".join(qtokens)
    preferred = {"button", "hyperlink", "edit", "menuitem", "listitem", "tabitem",
                 "checkbox", "radiobutton", "combobox", "treeitem", "splitbutton"}

    def score(name, ctype):
        n = _normalize_name(name)
        if not n:
            return 0
        ntoks = set(re.split(r"[^a-z0-9]+", (name or "").lower())) - generic
        n_core = "".join(t for t in re.split(r"[^a-z0-9]+", (name or "").lower())
                         if t and t not in generic)
        if n == qcore:
            s = 100
        elif len(n_core) >= 3 and (n_core in qcore or qcore in n_core):
            s = 75   # e.g. control "Search Box" -> core "search" inside the target phrase
        elif len(n) >= 3 and (n in qcore or qcore in n):
            s = 75
        else:
            inter = len(set(qtokens) & ntoks)
            union = len(set(qtokens) | ntoks) or 1
            s = 40 * inter / union
        if (ctype or "").lower() in preferred:
            s += 15
        return s

    try:
        fg = ctypes.windll.user32.GetForegroundWindow()
        windows = Desktop(backend="uia").windows()
    except Exception:
        return None
    windows.sort(key=lambda w: 0 if w.handle == fg else 1)

    deadline = time.monotonic() + 6
    candidates = []   # (score, x_frac, y_frac, label)
    for win in windows:
        if time.monotonic() > deadline:
            break
        try:
            if "My-Clicky" in (win.window_text() or ""):
                continue
            if win.class_name() in ("Progman", "WorkerW", "Shell_TrayWnd"):
                continue
        except Exception:
            continue

        nodes = 0
        window_candidates = []
        stack = []
        try:
            stack.extend(reversed(win.children()))
        except Exception:
            continue
        while stack:
            if nodes > 2500 or (nodes % 200 == 0 and time.monotonic() > deadline):
                break
            ctrl = stack.pop()
            nodes += 1
            try:
                stack.extend(reversed(ctrl.children()))
            except Exception:
                pass
            try:
                rect = ctrl.rectangle()
                width, height = rect.right - rect.left, rect.bottom - rect.top
                if width <= 0 or height <= 0:
                    continue
                cx, cy = (rect.left + rect.right) / 2, (rect.top + rect.bottom) / 2
                if not (0 <= cx < screen_w and 0 <= cy < screen_h):
                    continue
                name = ctrl.element_info.name or ""
                s = score(name, ctrl.element_info.control_type)
                if s >= 50:
                    window_candidates.append((s, cx / screen_w, cy / screen_h, name or target))
            except Exception:
                continue
        if win.handle == fg and window_candidates:
            # Foreground context beats matches in background windows, but a
            # tie within that window is not safe to guess.
            return _unique_location(window_candidates, screen_w, screen_h)
        candidates.extend(window_candidates)

    return _unique_location(candidates, screen_w, screen_h)


def _ocr_locate(target, clean_b64):
    """Resolve by reading on-screen text (Windows built-in OCR, en+fr).

    Second resolver in the chain (after UI Automation, before vision):
    OCR the screenshot (~0.4s), then find the word sequence whose text
    best matches the target. Returns (x_frac, y_frac, label) or None.
    """
    try:
        import asyncio

        from winsdk.windows.globalization import Language
        from winsdk.windows.graphics.imaging import BitmapDecoder
        from winsdk.windows.media.ocr import OcrEngine
        from winsdk.windows.storage.streams import DataWriter, InMemoryRandomAccessStream
    except Exception:
        return None

    try:
        png_bytes = base64.b64decode(clean_b64)
        img_w, img_h = Image.open(io.BytesIO(png_bytes)).size
    except Exception:
        return None

    async def _run():
        stream = InMemoryRandomAccessStream()
        writer = DataWriter(stream.get_output_stream_at(0))
        writer.write_bytes(png_bytes)
        await writer.store_async()
        writer.detach_stream()
        stream.seek(0)
        decoder = await BitmapDecoder.create_async(stream)
        bitmap = await decoder.get_software_bitmap_async()
        out = []
        for tag in ("en-US", "fr-FR"):
            engine = OcrEngine.try_create_from_language(Language(tag))
            if engine is None:
                continue
            result = await engine.recognize_async(bitmap)
            for li, line in enumerate(result.lines):
                for w in line.words:
                    r = w.bounding_rect
                    out.append((w.text, r.x, r.y, r.width, r.height, "{}:{}".format(tag, li)))
        return out

    try:
        words = asyncio.run(_run())
    except Exception:
        return None
    if not words:
        return None

    generic = {"the", "a", "an", "button", "box", "field", "icon", "menu",
               "item", "link", "text", "in", "on", "at"}
    qtokens = [t for t in re.findall(r"[^\W_]+", (target or "").lower()) if t not in generic]
    qcore = "".join(_normalize_name(t) for t in qtokens)
    if not qcore:
        return None

    lines = {}
    order = []
    for entry in words:
        key = entry[5]
        if key not in lines:
            lines[key] = []
            order.append(key)
        lines[key].append(entry)

    candidates = []   # (score, x_frac, y_frac, label)
    for key in order:
        ws = lines[key]
        for i in range(len(ws)):
            seqnorm = ""
            for j in range(i, min(i + 4, len(ws))):
                seqnorm += _normalize_name(ws[j][0])
                if seqnorm == qcore:
                    s = 100
                elif len(seqnorm) >= 3 and seqnorm in qcore and len(seqnorm) >= 0.6 * len(qcore):
                    # Substring match is fine for multi-word targets, but a
                    # short fragment ("add" inside "address bar") must not
                    # win — require at least 60% of the target covered.
                    s = 85
                elif len(seqnorm) >= 4 and qcore in seqnorm:
                    s = 85
                else:
                    continue
                seq_words = [w for w in ws[i:j + 1] if _normalize_name(w[0])]
                if not seq_words:
                    continue
                x0 = min(w[1] for w in seq_words); y0 = min(w[2] for w in seq_words)
                x1 = max(w[1] + w[3] for w in seq_words); y1 = max(w[2] + w[4] for w in seq_words)
                cand = (s, ((x0 + x1) / 2) / img_w, ((y0 + y1) / 2) / img_h,
                        " ".join(w[0] for w in seq_words)[:40])
                candidates.append(cand)
    return _unique_location(candidates, img_w, img_h)


def _ocr_refine(clean_b64, target, coarse):
    """Zoom-crop around an OCR coarse point and OCR the crop for a tighter center."""
    img = Image.open(io.BytesIO(base64.b64decode(clean_b64)))
    px, py = int(coarse[0] * img.width), int(coarse[1] * img.height)
    half = 250
    left = max(0, min(img.width - 2 * half, px - half))
    top = max(0, min(img.height - 2 * half, py - half))
    crop = img.crop((left, top, left + 2 * half, top + 2 * half))
    buf = io.BytesIO()
    crop.save(buf, format="PNG")
    crop_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    r = _ocr_locate(target, crop_b64)
    if not r:
        return coarse
    gx = (left + r[0] * crop.width) / img.width
    gy = (top + r[1] * crop.height) / img.height
    # Guard: if the crop matched a DIFFERENT occurrence of the phrase (e.g.
    # the same words quoted in a chat window), its jump will be large —
    # reject it and keep the coarse point.
    if abs(gx - coarse[0]) * img.width > 150 or abs(gy - coarse[1]) * img.height > 150:
        return coarse
    return (gx, gy, r[2])
