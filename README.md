# AI Content Factory

A local-first pipeline that turns ideas into short-form AI videos (9:16 vertical format for TikTok, Reels, and Shorts).

## Requirements

- Python 3.11+
- FFmpeg (optional, for rendering)

## Setup

```bash
cd ai-content-factory
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .
cp .env.example .env
# Edit .env with your API keys (optional for dry-run)
```

## Quick Start (Dry-Run — No API Keys Required)

```bash
python -m content_factory run --count 1 --theme "green screen superhero argument" --dry-run
```

## Commands

```bash
# Initialize project folders and verify config
python -m content_factory init

# Dry-run: all text artifacts with mocked providers
python -m content_factory run --count 1 --theme "green screen superhero argument" --dry-run

# Generate assets when API keys are configured
python -m content_factory run --count 1 --theme "green screen superhero argument" --generate-assets

# Resume a failed project
python -m content_factory resume --project outputs/<project_id>

# Run QA on an existing project
python -m content_factory qa --project outputs/<project_id>

# Assemble final video from existing assets
python -m content_factory render --project outputs/<project_id>

# Batch mode (dry-run)
python -m content_factory batch --count 10 --style-pack meme_green_screen --dry-run
```

## Environment Variables

See `.env.example` for all available variables. `DRY_RUN=true` by default — no paid API calls without explicit opt-in.

## Output Structure

Each run creates a timestamped folder under `outputs/`:

```
outputs/2026-06-15_green-screen-superhero-argument/
  idea.json
  script.json
  shots.json
  image_prompts.json
  video_prompts.json
  voice_lines.json
  metadata.json
  qa_report.json
  manifest.json
  images/
  clips/
  audio/
  captions/
  final/
```

## Provider Support

| Layer | Default | Status |
|---|---|---|
| LLM (text/scripts) | OpenRouter | Live when `OPENROUTER_API_KEY` is set |
| Image | Stub (dry-run) | Add `FAL_KEY` + `IMAGE_PROVIDER=fal_flux` to enable |
| Video | Stub (dry-run) | Add `RUNWAY_API_KEY` or `KLING_API_KEY` to enable |
| Voice | Stub (dry-run) | Live when `ELEVENLABS_API_KEY` is set |
| Editor | FFmpeg | Live when FFmpeg is on PATH |

## IP Safety

All default characters are original parody-safe archetypes. Named franchise characters require `rights_mode: true` in the style pack config and operator acknowledgment of rights/fair-use review.
