"""Low-level adapters: Ollama HTTP client and screen capture.

No app state: callers pass configuration in (url, model, timeouts, timing
context), so tests can swap the model or the executor freely.
"""
import base64
import io
import time

import mss
import mss.tools
import requests
from PIL import Image

from commands import FriendlyError


def capture_screen(max_width=None):
    """Grab the primary screen as (PIL image, original size)."""
    with mss.mss() as sct:
        shot = sct.grab(sct.monitors[1])                 # primary monitor
        png_bytes = mss.tools.to_png(shot.rgb, shot.size)

    img = Image.open(io.BytesIO(png_bytes))
    original_size = img.size
    if max_width and img.width > max_width:              # speed tweak
        ratio = max_width / img.width
        img = img.resize((max_width, int(img.height * ratio)), Image.LANCZOS)
    return img, original_size


def img_to_b64(img):
    """PIL image -> base64 PNG string (the only encode step)."""
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def ollama_chat(messages, model, url, temperature=0.2, num_ctx=8192,
                keep_alive="30m", connect_timeout=5, read_timeout=300,
                timing_ctx=None):
    """POST one chat request to Ollama; return the answer text.

    Records Ollama's own duration/count fields into `timing_ctx.ollama`
    when a timing context is given (never any content).
    """
    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        "think": False,                  # direct answer, no long internal reasoning
        "keep_alive": keep_alive,
        "options": {"temperature": temperature, "num_ctx": num_ctx},
    }

    call_t0 = time.perf_counter()
    try:
        response = requests.post(
            url, json=payload, timeout=(connect_timeout, read_timeout)
        )
    except requests.exceptions.ConnectionError:
        raise FriendlyError(
            "I can't reach Ollama on your computer.\n\n"
            "How to fix it:\n"
            "1. Open the Start menu and launch 'Ollama' (or run: ollama serve).\n"
            "2. Wait until it is listening on http://localhost:11434\n"
            "3. Then try again.\n\n"
            "Tip: check it works by opening http://localhost:11434 in your browser."
        )
    except requests.exceptions.Timeout:
        raise FriendlyError(
            "Ollama is running but did not answer in time.\n\n"
            "The first request loads the model into memory (roughly 4-6 GB RAM), "
            "which can take a minute on this PC. Try again - with keep_alive it "
            "should stay loaded for the next 30 minutes."
        )
    except requests.exceptions.RequestException as error:
        raise FriendlyError("Could not talk to Ollama.\n\nDetails: {}".format(error))

    if response.status_code == 404:
        raise FriendlyError(
            "The model '{}' is not installed in Ollama.\n\n"
            "Open a terminal and run this once:\n\n"
            "    ollama pull {}\n\n"
            "Then try again.".format(model, model)
        )
    if response.status_code != 200:
        raise FriendlyError(
            "Ollama returned an error (HTTP {}).\n\n{}".format(
                response.status_code, response.text[:600]
            )
        )

    try:
        data = response.json()
    except ValueError:
        raise FriendlyError(
            "Ollama sent something that is not valid JSON:\n\n" + response.text[:600]
        )

    if timing_ctx is not None:   # Ollama's own timings (ns -> ms); omit absent fields
        entry = {}
        for field in ("total_duration", "load_duration", "prompt_eval_duration", "eval_duration"):
            if isinstance(data.get(field), (int, float)):
                entry[field.replace("_duration", "_ms")] = round(data[field] / 1e6, 1)
        entry["wall_ms"] = round((time.perf_counter() - call_t0) * 1000, 1)
        # token COUNTS only (never content): lets us see image-token cost
        for field in ("prompt_eval_count", "eval_count"):
            if isinstance(data.get(field), int):
                entry[field.replace("_count", "_tokens")] = data[field]
        timing_ctx.ollama.append(entry)

    answer = (data.get("message") or {}).get("content", "").strip()
    if not answer:
        raise FriendlyError(
            "The model sent back an empty answer.\n\n"
            "Usually this means the model is not a vision model. "
            "Run this to switch to the right one:\n\n"
            "    ollama pull {}".format(model)
        )
    return answer
