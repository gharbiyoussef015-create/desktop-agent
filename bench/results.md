# Benchmark results (Slice F)

Date: 2026-12-22 · Model: qwen3.5:4b (digest d8b0f5e9760c) · ctx 8192 · Screen 1920×1080
Hardware: i7-9750H, 32 GB RAM, Quadro P1000 4 GB (partial offload, 15/33 layers per Dec 18 logs)
Ground truth: the app's own widget rectangles (exact). 4 targets × 2 warm runs per variant.

| Variant | Hit rate | Median | p95 | Notes |
|---|---|---|---|---|
| vision-1920 (current) | **0.50** | 20.5 s | 35.7 s | first run per target ~35 s, repeat ~5 s |
| vision-1280 | 0.375 | 10.6 s | 16.1 s | faster but **less accurate** |
| OCR resolver | 0.50 coverage | 0.61 s | — | 0.6 s per target, 100% of found ones hit |

## Decisions (pre-agreed rule: adopt only if accuracy does not drop)

- ❌ **1280 px: REJECTED.** It is ~2× faster but lost accuracy (0.375 vs 0.50 on the same
  targets). Our earlier 2-target A/B was too small and misleading; this confirms the
  user's real-world impression that 1280 made aiming worse. Stay at 1920 for vision.
- ✅ **OCR stays resolver #2.** Half the targets are plain text and it resolves them in
  0.6 s instead of ~35 s (Stop button and composer box have no matchable centre text).
- ✅ **Context 8192 unchanged** (earlier A/B: identical to 4096, 2060 tokens).

## Notable observations

- **Ollama caches the prompt when the image repeats**: the same screenshot costs ~5 s on the
  second call vs ~35 s on the first. Real use always has a new screenshot, so budget
  ~35–50 s per vision order, not 5 s.
- The two vision misses (Stop button, composer box) are honest hard cases: tiny glyph
  text and an empty container with no text at its centre.
- Cold start is included only as the warmup call, not in the medians.

## Caveats

- 4 targets, 2 runs each: directionally solid, not a full statistical study.
- UIA is live-only (needs real windows) so it is not in this frozen-image benchmark;
  measured separately: Brave address bar ~1.4 s.
- Token counts were missing from this run due to a field-name mismatch in the harness
  (fixed afterwards: `prompt_eval_tokens`).
