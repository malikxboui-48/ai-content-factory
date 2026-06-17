"""CEO-level pipeline orchestrator."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import yaml

from .agents import idea_agent, script_agent, shot_agent, prompt_agent, qa_agent, metadata_agent
from .project_store import ProjectStore
from .schemas import Manifest, ManifestProviders, ManifestFiles, VoiceLinesOutput
from .utils.json_io import write_json, read_json
from .utils.logging import get_logger

logger = get_logger(__name__)

_SRC = Path(__file__).resolve().parent
PROJECT_ROOT = _SRC.parent.parent


def _load_style_pack(name: str, config_dir: Path) -> dict:
    style_packs_file = config_dir / "style_packs.yaml"
    if style_packs_file.exists():
        with open(style_packs_file) as f:
            data = yaml.safe_load(f)
        packs = data.get("style_packs", {})
        if name in packs:
            return packs[name]
    return {"name": name, "visual_style": "bright cinematic 3D", "ip_safe": True, "duration_range": [25, 30]}


def _resolve_providers(dry_run: bool):
    from .providers.openrouter_llm import OpenRouterLLM, StubLLM
    from .providers.image_stub import ImageStub
    from .providers.video_stub import VideoStub
    from .providers.elevenlabs_voice import ElevenLabsVoice, VoiceStub
    from .providers.ffmpeg_editor import FFmpegEditor

    if dry_run or not os.environ.get("OPENROUTER_API_KEY"):
        llm = StubLLM()
        llm_name = "stub"
        logger.info("LLM: stub (dry-run)")
    else:
        llm = OpenRouterLLM()
        llm_name = "openrouter"
        logger.info(f"LLM: OpenRouter ({llm.model})")

    image_name = os.environ.get("IMAGE_PROVIDER", "flux_stub").strip()
    if not dry_run and image_name == "openrouter" and os.environ.get("OPENROUTER_API_KEY"):
        from .providers.openrouter_image import OpenRouterImage
        image_prov = OpenRouterImage()
        logger.info(f"Image: OpenRouter ({image_prov.model})")
    elif not dry_run and image_name == "fal_flux" and os.environ.get("FAL_KEY"):
        from .providers.fal_image import FalFluxImage
        image_prov = FalFluxImage()
        logger.info(f"Image: Fal ({image_prov.model})")
    else:
        image_prov = ImageStub()
        if image_name not in ("flux_stub", ""):
            logger.warning(f"Image provider {image_name!r} unavailable - using stub")

    video_name = os.environ.get("VIDEO_PROVIDER", "video_stub").strip()
    if not dry_run and video_name == "openrouter" and os.environ.get("OPENROUTER_API_KEY"):
        from .providers.openrouter_video import OpenRouterVideo
        video_prov = OpenRouterVideo()
        logger.info(f"Video: OpenRouter ({video_prov.model})")
    elif not dry_run and video_name == "fal_kling" and os.environ.get("FAL_KEY"):
        from .providers.fal_kling_video import FalKlingVideo
        video_prov = FalKlingVideo()
        logger.info(f"Video: Fal Kling ({video_prov.model})")
    else:
        video_prov = VideoStub()
        if video_name not in ("video_stub", ""):
            logger.warning(f"Video provider {video_name!r} unavailable - using stub")

    if not dry_run and os.environ.get("ELEVENLABS_API_KEY"):
        voice_prov = ElevenLabsVoice()
        voice_name = "elevenlabs"
    else:
        voice_prov = VoiceStub()
        voice_name = "voice_stub"

    return llm, llm_name, image_prov, video_prov, voice_prov, voice_name, FFmpegEditor()


def _parse_json(raw: str) -> dict:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    candidate = m.group() if m else raw
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        pass
    try:
        from json_repair import repair_json
        return json.loads(repair_json(candidate))
    except Exception as e:
        raise ValueError(f"Could not parse JSON: {candidate[:200]}") from e


def run_pipeline(
    theme: str,
    style_pack_name: str = "meme_green_screen",
    dry_run: bool = True,
    generate_assets: bool = False,
    outputs_dir: Path = Path("outputs"),
    config_dir: Path = Path("config"),
) -> Path:
    logger.info(f"Pipeline start | theme={theme!r} | dry_run={dry_run} | generate_assets={generate_assets}")

    store = ProjectStore(outputs_dir)
    project_path = store.create(theme)
    logger.info(f"Project: {project_path.name}")

    style_pack = _load_style_pack(style_pack_name, config_dir)
    llm, llm_name, image_prov, video_prov, voice_prov, voice_name, editor = _resolve_providers(dry_run)

    manifest = Manifest(
        project_id=project_path.name,
        theme=theme,
        duration_seconds=style_pack.get("duration_range", [25, 30])[0],
        providers=ManifestProviders(
            llm=llm_name,
            image=os.environ.get("IMAGE_PROVIDER", "flux_stub"),
            video=os.environ.get("VIDEO_PROVIDER", "video_stub"),
            voice=voice_name,
            editor="ffmpeg",
        ),
        dry_run=dry_run,
    )
    write_json(project_path / "manifest.json", manifest)

    idea_out = idea_agent.run(llm, theme, style_pack, project_path, PROJECT_ROOT)
    script_out = script_agent.run(llm, idea_out, project_path, PROJECT_ROOT)
    shots_out = shot_agent.run(llm, script_out, project_path, PROJECT_ROOT)
    image_prompts_out = prompt_agent.run_image_prompts(llm, shots_out, project_path, PROJECT_ROOT)
    video_prompts_out = prompt_agent.run_video_prompts(llm, shots_out, image_prompts_out, project_path, PROJECT_ROOT)

    voice_prompt_file = PROJECT_ROOT / "prompts" / "voice_agent.md"
    voice_sys = voice_prompt_file.read_text() if voice_prompt_file.exists() else "You are the Voice Agent. Return valid JSON only."
    voice_user = (
        f"voice_lines\n\nScript:\n{script_out.model_dump_json(indent=2)}\n\n"
        f"Shots:\n{shots_out.model_dump_json(indent=2)}"
    )
    voice_data = _parse_json(llm.complete(voice_sys, voice_user))
    voice_out = VoiceLinesOutput.model_validate(voice_data)
    write_json(project_path / "voice_lines.json", voice_out)

    idea_data = read_json(project_path / "idea.json")
    script_data = read_json(project_path / "script.json")
    metadata_agent.run(llm, idea_data, script_data, style_pack, project_path, PROJECT_ROOT)

    if generate_assets:
        for line in voice_out.voice_lines:
            voice_prov.synthesize(line.text, line.voice_assignment, line.line_id, project_path / "audio")
        for ip in image_prompts_out.image_prompts:
            image_prov.generate(ip.positive_prompt, ip.negative_prompt, ip.shot_id, project_path / "images")
        for vp in video_prompts_out.video_prompts:
            image_prov_path = str(project_path / "images" / f"{vp.shot_id}.png")
            try:
                video_prov.generate(image_prov_path, vp.full_prompt, vp.shot_id, project_path / "clips")
            except Exception as e:
                logger.error(f"Video shot {vp.shot_id} failed, continuing: {e}")

    artifacts = {
        "idea": read_json(project_path / "idea.json"),
        "script": read_json(project_path / "script.json"),
        "shots": read_json(project_path / "shots.json"),
        "image_prompts": read_json(project_path / "image_prompts.json"),
        "video_prompts": read_json(project_path / "video_prompts.json"),
        "voice_lines": read_json(project_path / "voice_lines.json"),
        "metadata": read_json(project_path / "metadata.json"),
    }
    qa_out = qa_agent.run(llm, project_path, artifacts, PROJECT_ROOT)

    final_path = ""
    if generate_assets and qa_out.status == "pass":
        final_path = editor.assemble(project_path, manifest)

    manifest.status = "rendered" if final_path else ("qa_pass" if qa_out.status == "pass" else "qa_fail")
    write_json(project_path / "manifest.json", manifest)

    logger.info(f"Pipeline complete | status={manifest.status}")
    return project_path
