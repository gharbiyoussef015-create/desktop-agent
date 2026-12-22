"""Slice F: honest aiming benchmark.

Ground truth = the app's own widget rectangles (exact, reproducible).
One frozen screenshot, then each variant resolves the SAME targets:
  - vision full 1920 (current default)
  - vision full 1280 (the reverted speed experiment - evidence decides)
  - OCR coverage (fast resolver) on the same targets
UIA is live-only (needs real windows), so it is measured separately: not here.

Metadata recorded: model, its Ollama digest, image sizes, prompt/eval token
counts, warm runs only (cold start is measured once per variant as warmup).

Run from the repo root:
    $env:MYCLICKY_TIMING="1"; .venv\\Scripts\\python.exe bench\\bench.py
"""
import importlib.util
import json
import statistics
import sys
import time
from pathlib import Path

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("hybrid", str(ROOT / "myclicky.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
mod.TIMING_ENABLED = True

import tkinter as tk

RUNS = 2          # warm runs per target per variant

root = tk.Tk()
app = mod.MyClickyHybrid(root)
app._set_view("expanded", focus_composer=False)
for _ in range(30):
    root.update()
    time.sleep(0.02)

# Ground truth: exact widget rectangles on screen
widgets = {
    "the Confirm clicks checkbox": app.confirm_chk,
    "the ▶ Do it button": app.ask_btn,
    "the ⏹ Stop button": app.stop_btn,
    "the message composer box": app.question,
}
targets = []
for text, widget in widgets.items():
    x, y = widget.winfo_rootx(), widget.winfo_rooty()
    w, h = widget.winfo_width(), widget.winfo_height()
    targets.append((text, (x, y, x + w, y + h)))
print("ground truth:", [(t, b) for t, b in targets])

img, orig = mod.screenshot_image(max_width=1920)
Path(__file__).parent.mkdir(exist_ok=True)
img.save(Path(__file__).parent / "fixture.png")
W, H = orig
print("fixture saved:", orig)

model_digest = "unknown"
try:
    import subprocess

    out = subprocess.run(["ollama", "list"], capture_output=True, text=True, timeout=30).stdout
    for line in out.splitlines():
        if line.startswith(mod.MODEL.split(":")[0]):
            model_digest = line.split()[1]
except Exception:
    pass


def box_frac(box):
    return (box[0] / W, box[1] / H, box[2] / W, box[3] / H)


def hit(pt, box):
    fx = box_frac(box)
    return fx[0] <= pt[0] <= fx[2] and fx[1] <= pt[1] <= fx[3]


def run_variant(name, image, targets):
    grid = mod._img_b64(mod.annotate_grid(image))
    # warmup (cold start) - not measured
    mod.ask_ollama_point_grid(grid, "the message composer box")
    rows = []
    for text, box in targets:
        for run in range(RUNS):
            ctx = mod._Timing()
            token = mod._timing_ctx.set(ctx)
            t0 = time.time()
            try:
                x, y, label = mod.ask_ollama_point_grid(grid, text)
                ok = hit((x, y), box)
            except Exception as exc:
                ok, label, x, y = False, "ERROR " + str(exc)[:60], -1, -1
            seconds = time.time() - t0
            mod._timing_ctx.reset(token)
            ollama = ctx.ollama[-1] if ctx.ollama else {}
            rows.append({
                "variant": name, "target": text, "run": run, "hit": ok,
                "seconds": round(seconds, 1), "label": label,
                "prompt_tokens": ollama.get("prompt_eval_tokens"),
                "prompt_eval_ms": ollama.get("prompt_eval_ms"),
            })
            print(f"  {name} | {text[:38]:38s} hit={ok} {seconds:5.1f}s "
                  f"tokens={ollama.get('prompt_tokens')}")
    return rows

small = img.resize((1280, int(H * 1280 / W)), Image.LANCZOS)
rows = []
rows += run_variant("vision-1920", img, targets)
rows += run_variant("vision-1280", small, targets)

# OCR coverage (fast resolver) on the same targets
ocr_rows = []
for text, box in targets:
    t0 = time.time()
    buf = __import__("io").BytesIO()
    img.save(buf, format="PNG")
    b64 = mod._img_b64(img)
    r = mod._ocr_locate(text, b64)
    ocr_rows.append({"target": text, "found": r is not None,
                     "hit": bool(r and hit((r[0], r[1]), box)),
                     "seconds": round(time.time() - t0, 2)})
    print(f"  OCR | {text[:38]:38s} found={r is not None} "
          f"hit={ocr_rows[-1]['hit']} {ocr_rows[-1]['seconds']}s")

summary = {}
for variant in ("vision-1920", "vision-1280"):
    v = [r for r in rows if r["variant"] == variant]
    summary[variant] = {
        "hit_rate": round(sum(r["hit"] for r in v) / len(v), 3),
        "median_s": statistics.median(r["seconds"] for r in v),
        "p95_s": sorted(r["seconds"] for r in v)[max(0, int(len(v) * 0.95) - 1)],
        "prompt_tokens": v[0]["prompt_tokens"],
    }
ocr_summary = {
    "coverage": round(sum(r["found"] for r in ocr_rows) / len(ocr_rows), 3),
    "hit_rate": round(sum(r["hit"] for r in ocr_rows) / len(ocr_rows), 3),
    "median_s": statistics.median(r["seconds"] for r in ocr_rows),
}

meta = {
    "date": time.strftime("%Y-%m-%d %H:%M"),
    "model": mod.MODEL, "model_digest": model_digest,
    "num_ctx": mod.NUM_CTX, "screen": orig,
    "runs_per_target": RUNS, "targets": len(targets),
    "gpu_note": "Quadro P1000 4 GB - partial offload (15/33 layers per Dec 18 Ollama logs)",
}
out = {"meta": meta, "summary": summary, "ocr": ocr_summary, "raw": rows, "ocr_raw": ocr_rows}
Path(__file__).parent.joinpath("results.json").write_text(
    json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
print("\nSUMMARY:")
print(json.dumps({"meta": meta, "summary": summary, "ocr": ocr_summary}, indent=2))
root.destroy()
