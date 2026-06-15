# AI Content Factory — Handoff Notes

**Date:** 2026-06-15  
**Status:** MVP complete, dry-run pipeline fully working, all tests green  
**Repo:** `ai-content-factory` (private)

---

## What Was Built

A local-first Python CLI that turns a single theme string into a complete short-form video project folder. One command produces 9 validated JSON artifacts ready for asset generation.

**Stack:** Python 3.11 · Click · Pydantic v2 · OpenRouter (LLM) · Stub adapters for image/video/voice · FFmpeg for final assembly

---

## Where Things Stand

| Phase | Status | Notes |
|---|---|---|
| 0 — Repo structure | ✅ Done | All folders, configs, prompts in place |
| 1 — Dry-run pipeline | ✅ Done | Runs zero-key, 9 artifacts, QA 92/100 |
| 2 — LLM integration | ✅ Done | OpenRouter adapter + retry, falls back to stub if no key |
| 3 — Image generation | 🔲 Stub only | Adapter slots ready (`image_stub.py`), needs Fal/Replicate key |
| 4 — Video generation | 🔲 Stub only | Adapter slot ready (`video_stub.py`), needs Runway/Kling key |
| 5 — Voice generation | 🔲 Stub only | ElevenLabs adapter written, needs `ELEVENLABS_API_KEY` |
| 6 — FFmpeg render | 🔲 Wired, untested | `ffmpeg_editor.py` ready, needs real clips first |
| 7 — Batch mode | ✅ Done | `batch` CLI command works with 10 preset themes |

---

## First Thing To Do

```bash
cd ai-content-factory
python -m venv .venv && source .venv/bin/activate
pip install -e .
cp .env.example .env
# Add OPENROUTER_API_KEY to .env
python -m content_factory run --count 1 --theme "green screen superhero argument" --no-dry-run
```

That will run the full pipeline with real LLM output instead of mock data.

---

## Key Files

| File | What it does |
|---|---|
| `src/content_factory/pipeline.py` | CEO orchestrator — calls every agent in order |
| `src/content_factory/providers/openrouter_llm.py` | LLM adapter + `StubLLM` mock for dry-run |
| `src/content_factory/providers/image_stub.py` | Replace with real Fal/Replicate adapter (Phase 3) |
| `src/content_factory/providers/video_stub.py` | Replace with real Runway/Kling adapter (Phase 4) |
| `src/content_factory/providers/elevenlabs_voice.py` | Voice adapter — just needs the API key |
| `src/content_factory/schemas.py` | Pydantic models for every artifact |
| `config/style_packs.yaml` | Add new style packs here |
| `prompts/*.md` | Agent system prompts — tune these to change output quality |

---

## Adding a Real Image Provider (Phase 3)

1. Create `src/content_factory/providers/fal_image.py` that extends `ImageProvider` from `base.py`
2. Implement `generate(prompt, negative_prompt, shot_id, output_dir) -> str`
3. In `pipeline.py` → `_resolve_providers()`, swap `ImageStub()` for `FalImage()` when `IMAGE_PROVIDER=fal_flux`
4. Set `FAL_KEY` in `.env`

The same pattern applies for Runway/Kling video providers.

---

## CLI Commands

```bash
# Dry-run (no keys needed)
python -m content_factory run --count 1 --theme "your theme" --dry-run

# Real LLM output
python -m content_factory run --count 1 --theme "your theme" --no-dry-run

# With real image/video/voice generation
python -m content_factory run --count 1 --theme "your theme" --generate-assets --no-dry-run

# QA an existing project
python -m content_factory qa --project outputs/<project_id>

# Assemble final video (needs real clips in clips/)
python -m content_factory render --project outputs/<project_id>

# Batch 10 projects overnight
python -m content_factory batch --count 10 --style-pack meme_green_screen --dry-run
```

---

## Environment Variables

```
OPENROUTER_API_KEY=    # Required for real LLM output
OPENROUTER_MODEL=anthropic/claude-sonnet-4-5

IMAGE_PROVIDER=flux_stub   # Change to fal_flux or replicate_flux when ready
FAL_KEY=
REPLICATE_API_TOKEN=

VIDEO_PROVIDER=video_stub  # Change to runway or kling when ready
RUNWAY_API_KEY=
KLING_API_KEY=

VOICE_PROVIDER=voice_stub  # Change to elevenlabs when ready
ELEVENLABS_API_KEY=

DRY_RUN=true   # Set false to enable paid generation
```

---

## Tests

```bash
pytest tests/ -v   # 16 tests, all should pass
```

Tests cover: schema validation, project store, and full end-to-end dry-run pipeline.

---

## Output Structure

Every run creates:

```
outputs/2026-06-15_green-screen-superhero-argument/
  idea.json          ← selected concept + all ideas
  script.json        ← timed beats with dialogue
  shots.json         ← 4-10 shots with camera/action details
  image_prompts.json ← per-shot image generation prompts
  video_prompts.json ← per-shot motion prompts
  voice_lines.json   ← dialogue split by character + sound cues
  metadata.json      ← title, caption, hashtags, posting notes
  qa_report.json     ← pass/fail + score + fixes
  manifest.json      ← project status + provider record
  images/   clips/   audio/   captions/   final/
```

---

## IP / Rights Note

All default characters are original parody-safe archetypes. To enable named franchise characters, set `rights_mode: true` in the style pack config — this requires your own rights/fair-use review before use.
