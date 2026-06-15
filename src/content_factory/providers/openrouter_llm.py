"""OpenRouter LLM provider and dry-run stub."""

from __future__ import annotations

import json
import os

import httpx

from ..utils.logging import get_logger
from ..utils.retry import with_retry
from .base import LLMProvider

logger = get_logger(__name__)

# ── Live provider ──────────────────────────────────────────────────────────────

class OpenRouterLLM(LLMProvider):
    def __init__(self):
        self.api_key = os.environ.get("OPENROUTER_API_KEY", "")
        self.model = os.environ.get("OPENROUTER_MODEL", "anthropic/claude-sonnet-4-5")
        self.base_url = "https://openrouter.ai/api/v1"
        if not self.api_key:
            raise EnvironmentError("OPENROUTER_API_KEY is not set")

    @with_retry(attempts=3, min_wait=2, max_wait=16)
    def complete(self, system_prompt: str, user_message: str) -> str:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/ai-content-factory",
            "X-Title": "AI Content Factory",
        }
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            "temperature": 0.85,
            "max_tokens": 4096,
        }
        logger.debug(f"OpenRouter: model={self.model}")
        with httpx.Client(timeout=120) as client:
            response = client.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=payload,
            )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]


# ── Stub (dry-run) ─────────────────────────────────────────────────────────────

_MOCK_IDEA = {
    "ideas": [
        {
            "title": "Green Screen Meltdown",
            "hook": "Giant green gym monster bursts through a fake wall in the first second",
            "characters": [
                "Angry Gym Monster (original archetype)",
                "Clean-Cut Flying Hero (original archetype)",
            ],
            "conflict": "The gym monster accuses the flying hero of breaking the green screen wall",
            "visual_gimmick": "The green screen rips open revealing they are in a tiny office",
            "punchline": "A tired office worker spins around and says 'Can you two keep it down?'",
            "estimated_duration": 25,
            "retention_reason": "Fast visual hook, relatable workplace humor, surprising reveal subverts expectations",
        }
    ],
    "selected_idea_index": 0,
}

_MOCK_SCRIPT = {
    "title": "Green Screen Meltdown",
    "total_duration_seconds": 25,
    "beats": [
        {
            "timestamp_seconds": 0,
            "duration_seconds": 2,
            "action": "Monster bursts through wall",
            "dialogue": None,
            "sound_cues": ["crash", "rumble"],
            "visual_notes": "Low angle dramatic entry, dust particles",
        },
        {
            "timestamp_seconds": 2,
            "duration_seconds": 5,
            "action": "Monster points accusingly at Hero",
            "dialogue": "YOU broke my green screen wall!",
            "sound_cues": ["accusatory sting"],
            "visual_notes": "Close-up on monster's furious face",
        },
        {
            "timestamp_seconds": 7,
            "duration_seconds": 5,
            "action": "Hero crosses arms defiantly",
            "dialogue": "I was nowhere near that wall.",
            "sound_cues": [],
            "visual_notes": "Hero hovers slightly off ground",
        },
        {
            "timestamp_seconds": 12,
            "duration_seconds": 8,
            "action": "They argue louder, green screen shakes",
            "dialogue": None,
            "sound_cues": ["arguing sfx", "rumble intensifies"],
            "visual_notes": "Camera shakes, green fabric tears at edges",
        },
        {
            "timestamp_seconds": 20,
            "duration_seconds": 5,
            "action": "Green screen rips open revealing small office",
            "dialogue": "Can you two PLEASE keep it down?",
            "sound_cues": ["fabric tear", "office ambience"],
            "visual_notes": "Office worker spins in chair, exhausted expression",
        },
    ],
    "hook_summary": "Giant monster crashes through wall in first second",
    "payoff_summary": "Reveal that the entire scene was in a tiny office the whole time",
}

_MOCK_SHOTS = {
    "shots": [
        {
            "shot_id": "shot_01",
            "duration_seconds": 2,
            "location": "Green screen studio set",
            "characters": [
                {
                    "name": "Gym Monster",
                    "action": "Crashes through wall",
                    "expression": "Furious, teeth clenched",
                    "position": "Center frame, low angle",
                }
            ],
            "camera": "Low angle wide shot, slight upward tilt",
            "action_description": "Monster bursts through a large green screen panel in a cloud of dust",
            "dialogue": None,
            "required_image_prompt_summary": "Massive green muscle monster bursting through green screen wall, dust cloud, dramatic low angle",
            "required_video_prompt_summary": "Monster crashes through wall with explosive forward motion, debris flying",
            "audio_notes": "Loud crash and rumble SFX",
            "caption_text": "",
        },
        {
            "shot_id": "shot_02",
            "duration_seconds": 5,
            "location": "Green screen studio set",
            "characters": [
                {
                    "name": "Gym Monster",
                    "action": "Points accusingly",
                    "expression": "Furious, eyes wide",
                    "position": "Left frame",
                },
                {
                    "name": "Flying Hero",
                    "action": "Recoils slightly",
                    "expression": "Surprised then defensive",
                    "position": "Right frame, hovering",
                },
            ],
            "camera": "Medium two-shot, slightly low angle",
            "action_description": "Monster jabs finger at hero while hero crosses arms",
            "dialogue": "YOU broke my green screen wall!",
            "required_image_prompt_summary": "Green monster and blue-suited hero facing off in studio, dramatic lighting",
            "required_video_prompt_summary": "Monster points finger aggressively at hero who responds with defensive arm cross",
            "audio_notes": "Accusatory musical sting",
            "caption_text": "YOU BROKE MY GREEN SCREEN!",
        },
        {
            "shot_id": "shot_03",
            "duration_seconds": 5,
            "location": "Green screen studio set",
            "characters": [
                {
                    "name": "Flying Hero",
                    "action": "Crosses arms, tilts head",
                    "expression": "Indignant, confident",
                    "position": "Center frame, hovering 1 foot up",
                }
            ],
            "camera": "Medium close-up, eye level",
            "action_description": "Hero hovers defiantly, cape drifting",
            "dialogue": "I was nowhere near that wall.",
            "required_image_prompt_summary": "Clean-cut blue-suited hero hovering, arms crossed, confident expression",
            "required_video_prompt_summary": "Hero floats in place, cape subtly moving, holds defiant pose",
            "audio_notes": "Silence for comedic effect",
            "caption_text": "I WAS NOWHERE NEAR IT.",
        },
        {
            "shot_id": "shot_04",
            "duration_seconds": 8,
            "location": "Green screen studio set",
            "characters": [
                {
                    "name": "Gym Monster",
                    "action": "Shakes fists",
                    "expression": "Screaming",
                    "position": "Left",
                },
                {
                    "name": "Flying Hero",
                    "action": "Gestures back wildly",
                    "expression": "Arguing loudly",
                    "position": "Right",
                },
            ],
            "camera": "Wide shot, camera shake",
            "action_description": "Both argue intensely, green screen fabric shakes and tears at edges",
            "dialogue": None,
            "required_image_prompt_summary": "Both characters arguing in studio, green screen tearing at edges, chaotic energy",
            "required_video_prompt_summary": "Both characters gesture wildly, green screen fabric shakes and tears",
            "audio_notes": "Overlapping arguing SFX, rumble intensifies",
            "caption_text": "THEY'VE BEEN AT IT FOR HOURS",
        },
        {
            "shot_id": "shot_05",
            "duration_seconds": 5,
            "location": "Tiny cluttered office revealed",
            "characters": [
                {
                    "name": "Office Worker",
                    "action": "Spins in chair to face camera",
                    "expression": "Exhausted, done with it",
                    "position": "Center, seated",
                },
                {
                    "name": "Gym Monster",
                    "action": "Freeze, looks embarrassed",
                    "expression": "Sheepish",
                    "position": "Background left",
                },
                {
                    "name": "Flying Hero",
                    "action": "Freeze, looks embarrassed",
                    "expression": "Sheepish",
                    "position": "Background right",
                },
            ],
            "camera": "Medium shot revealing small office behind torn green screen",
            "action_description": "Green screen tears open revealing tiny cramped office",
            "dialogue": "Can you two PLEASE keep it down?",
            "required_image_prompt_summary": "Torn green screen revealing tiny office, tired worker in chair",
            "required_video_prompt_summary": "Green screen tears open like curtain, worker spins to face camera",
            "audio_notes": "Fabric tear SFX then sudden office ambience quiet",
            "caption_text": "CAN YOU TWO PLEASE KEEP IT DOWN?",
        },
    ]
}

_MOCK_IMAGE_PROMPTS = {
    "image_prompts": [
        {
            "shot_id": "shot_01",
            "positive_prompt": "massive green muscular monster character bursting through a large green screen studio wall, dramatic dust explosion, cinematic 3D render, bright studio lighting, low angle dramatic shot, vivid colors, exaggerated cartoon proportions, vertical 9:16 composition, high detail",
            "negative_prompt": "text, watermark, logo, real person, photorealistic human, dark scene, blurry, low quality",
            "aspect_ratio": "9:16",
            "style_tags": ["cinematic 3D", "bright", "action"],
            "character_reference_notes": "Monster: green skin, massive build, torn tank top, exaggerated angry face",
        },
        {
            "shot_id": "shot_02",
            "positive_prompt": "green muscular monster pointing accusingly at a blue-suited flying hero in a bright studio set, dramatic two-shot, exaggerated expressions, cinematic 3D render, vivid studio lighting, medium shot, vertical 9:16 composition",
            "negative_prompt": "text, watermark, logo, real person, blurry, low quality, dark lighting",
            "aspect_ratio": "9:16",
            "style_tags": ["cinematic 3D", "character drama", "bright studio"],
            "character_reference_notes": "Monster: green, massive, torn tank top. Hero: blue suit, cape, clean-cut, hovering",
        },
        {
            "shot_id": "shot_03",
            "positive_prompt": "clean-cut blue-suited flying hero hovering one foot off the ground, arms crossed defiantly, confident expression, cape drifting, bright green screen studio background, cinematic 3D render, medium close-up, vertical 9:16 composition",
            "negative_prompt": "text, watermark, logo, real person, blurry, low quality",
            "aspect_ratio": "9:16",
            "style_tags": ["cinematic 3D", "hero", "defiant"],
            "character_reference_notes": "Hero: blue suit with cape, clean-cut appearance, hovering 1 foot off ground",
        },
        {
            "shot_id": "shot_04",
            "positive_prompt": "green monster and blue hero arguing wildly in a studio, green screen fabric tearing at edges, chaotic energy, both gesturing with exaggerated expressions, cinematic 3D render, wide shot, vivid lighting, vertical 9:16 composition",
            "negative_prompt": "text, watermark, logo, real person, low quality",
            "aspect_ratio": "9:16",
            "style_tags": ["cinematic 3D", "chaos", "argument"],
            "character_reference_notes": "Same costumes as shots 01-03, green screen now visibly damaged",
        },
        {
            "shot_id": "shot_05",
            "positive_prompt": "torn green screen fabric revealing a tiny cluttered office, exhausted office worker in rolling chair spinning to face camera, green monster and blue hero visible in background looking embarrassed, bright cinematic 3D render, medium shot, vertical 9:16 composition",
            "negative_prompt": "text, watermark, logo, real person, large office, dark lighting, blurry",
            "aspect_ratio": "9:16",
            "style_tags": ["cinematic 3D", "reveal", "office", "comedy"],
            "character_reference_notes": "Worker: business casual, office chair. Monster and hero in background, sheepish expressions",
        },
    ]
}

_MOCK_VIDEO_PROMPTS = {
    "video_prompts": [
        {
            "shot_id": "shot_01",
            "duration_seconds": 2,
            "subject_action": "Monster lunges forward explosively through the wall panel, arms spread wide, mouth open in a roar",
            "camera_motion": "Static low angle with slight upward tilt as monster enters frame",
            "emotion_arc": "Explosive furious entry — maximum anger from frame one",
            "physics_notes": "Large dust cloud bursts outward, green screen fragments fly, tank top ripples",
            "background_behavior": "Green screen panel shatters and falls, studio lights sway",
            "consistency_notes": "Monster must remain green with massive build and torn tank top throughout",
            "full_prompt": "Massive green monster character explodes through a studio green screen wall, lunging forward with arms wide and mouth open roaring, huge dust cloud bursts outward with debris flying, camera at low angle with slight tilt up, 2 seconds, vivid cinematic 3D, no text or logos",
        },
        {
            "shot_id": "shot_02",
            "duration_seconds": 5,
            "subject_action": "Monster jabs index finger repeatedly at hero; hero recoils then crosses arms in defiance",
            "camera_motion": "Static medium two-shot, holds steady",
            "emotion_arc": "Monster: pure rage. Hero: surprise transitioning to defensive indignation",
            "physics_notes": "Monster's finger jabs create slight air disturbance, hero's cape shifts",
            "background_behavior": "Damaged green screen hangs in background, studio lights steady",
            "consistency_notes": "Monster green with massive build; hero in blue suit with cape, hovering 6 inches off floor",
            "full_prompt": "Green monster jabs finger accusingly at blue-suited hovering hero in studio, monster furious and pointing, hero recoils then crosses arms, static medium two-shot, cape shifts on hero, 5 seconds, cinematic 3D vivid, no text or logos",
        },
        {
            "shot_id": "shot_03",
            "duration_seconds": 5,
            "subject_action": "Hero holds arms crossed pose, tilts head slightly with raised eyebrow, cape drifts gently",
            "camera_motion": "Static medium close-up at eye level",
            "emotion_arc": "Confident indignation throughout, slight smugness",
            "physics_notes": "Cape drifts in gentle unseen breeze, hero maintains hover height",
            "background_behavior": "Studio background blurred and steady",
            "consistency_notes": "Blue suit with cape, hovering 1 foot off ground, clean-cut appearance",
            "full_prompt": "Blue-suited hero hovers 1 foot off ground with arms crossed and raised eyebrow, cape drifts in gentle breeze, medium close-up static camera, 5 seconds, cinematic 3D, no text or logos",
        },
        {
            "shot_id": "shot_04",
            "duration_seconds": 8,
            "subject_action": "Both characters gesture wildly at each other simultaneously, green screen fabric shakes and tears at edges",
            "camera_motion": "Wide shot with subtle handheld shake building over 8 seconds",
            "emotion_arc": "Both characters escalating from argument to screaming match",
            "physics_notes": "Green screen fabric flaps and tears at upper corners, hero hair and cape whip",
            "background_behavior": "Green screen physically shakes, damage spreading from edges inward",
            "consistency_notes": "Same costumes throughout, green screen must show progressive damage",
            "full_prompt": "Green monster and blue hero both gesturing wildly and arguing loudly, green screen fabric shaking and tearing, wide shot with building handheld shake, escalating to screaming, 8 seconds, cinematic 3D vivid, no text or logos",
        },
        {
            "shot_id": "shot_05",
            "duration_seconds": 5,
            "subject_action": "Green screen tears open, camera pulls back revealing tiny office, tired worker spins in chair",
            "camera_motion": "Quick pull back / zoom out as green screen tears, settles on medium shot",
            "emotion_arc": "Comedy reveal — worker exhausted, monster and hero instantly sheepish",
            "physics_notes": "Green screen fabric tears with realistic cloth physics",
            "background_behavior": "Tiny cluttered office: desk, monitors, stacked papers in cramped space",
            "consistency_notes": "Worker: office casual clothes, exhausted. Monster and hero embarrassed in background",
            "full_prompt": "Green screen tears open dramatically as camera pulls back to reveal tiny cramped office, tired worker in rolling chair spins 180 degrees to face camera, monster and hero look sheepish in background, medium reveal shot, 5 seconds, cinematic 3D, comedy timing, no text or logos",
        },
    ]
}

_MOCK_VOICE_LINES = {
    "voice_lines": [
        {
            "line_id": "line_01",
            "shot_id": "shot_02",
            "character": "Gym Monster",
            "text": "YOU broke my green screen wall!",
            "tone_notes": "furious, shouting, accusatory, peak anger",
            "estimated_duration_seconds": 2.5,
            "voice_assignment": "villain",
        },
        {
            "line_id": "line_02",
            "shot_id": "shot_03",
            "character": "Flying Hero",
            "text": "I was nowhere near that wall.",
            "tone_notes": "calm, confident, slightly smug, measured",
            "estimated_duration_seconds": 2.0,
            "voice_assignment": "hero",
        },
        {
            "line_id": "line_03",
            "shot_id": "shot_05",
            "character": "Office Worker",
            "text": "Can you two PLEASE keep it down?",
            "tone_notes": "exhausted, barely patient, emphasis on PLEASE",
            "estimated_duration_seconds": 2.5,
            "voice_assignment": "narrator",
        },
    ],
    "sound_cues": [
        {"cue_id": "cue_01", "shot_id": "shot_01", "description": "Loud crash and rumble as monster bursts through wall", "timing_seconds": 0},
        {"cue_id": "cue_02", "shot_id": "shot_02", "description": "Accusatory musical sting", "timing_seconds": 2.0},
        {"cue_id": "cue_03", "shot_id": "shot_04", "description": "Overlapping arguing SFX, rumble intensifies", "timing_seconds": 12.0},
        {"cue_id": "cue_04", "shot_id": "shot_05", "description": "Fabric tear SFX then sudden quiet office ambience", "timing_seconds": 20.0},
    ],
}

_MOCK_METADATA = {
    "title": "They Broke The Green Screen (Plot Twist)",
    "caption": "When two overpowered guys can't stop arguing for 5 seconds who do you think broke it?",
    "hashtags": ["#greenscreen", "#animation", "#ai", "#comedy", "#gymlife", "#plottwist", "#aiart", "#shorts", "#viral", "#funny", "#officelife", "#aianimation", "#3danimation", "#trending"],
    "posting_notes": {
        "best_time": "Tuesday-Thursday, 6-9pm local time",
        "platform_order": ["TikTok", "Reels", "Shorts"],
        "content_warnings": [],
    },
    "alt_titles": [
        "The Green Screen Was In A Tiny Office THE WHOLE TIME",
        "POV: Two Giant Characters Won't Stop Fighting At Work",
    ],
}

_MOCK_QA = {
    "status": "pass",
    "score": 92,
    "checks": [
        {"check_name": "RETENTION", "result": "pass", "notes": "Hook delivers in under 2 seconds with monster crash. Clear payoff with office reveal.", "fix": None},
        {"check_name": "CLARITY", "result": "pass", "notes": "All shots have clear describable actions.", "fix": None},
        {"check_name": "CONTINUITY", "result": "pass", "notes": "Character descriptions consistent across all 5 shots.", "fix": None},
        {"check_name": "IP SAFETY", "result": "pass", "notes": "All characters are original parody-safe archetypes.", "fix": None},
        {"check_name": "MISSING FILES", "result": "pass", "notes": "All required JSON artifacts present.", "fix": None},
        {"check_name": "IMPOSSIBLE SHOTS", "result": "pass", "notes": "All 5 shots are achievable with image-to-video generation.", "fix": None},
        {"check_name": "DIALOGUE LENGTH", "result": "pass", "notes": "All lines are under 20 words. No dead air.", "fix": None},
        {"check_name": "PROMPT QUALITY", "result": "pass", "notes": "All prompts include aspect ratio, style, characters, action, and negatives.", "fix": None},
        {"check_name": "RENDER READINESS", "result": "warning", "notes": "Assets are stubs in dry-run mode.", "fix": "Set DRY_RUN=false and configure IMAGE_PROVIDER and VIDEO_PROVIDER to generate real assets."},
    ],
    "critical_issues": [],
    "warnings": ["Assets are placeholder stubs — set DRY_RUN=false with API keys to generate real media"],
    "recommendations": [
        "Add OPENROUTER_API_KEY to .env for LLM-generated content",
        "Add FAL_KEY and set IMAGE_PROVIDER=fal_flux for real image generation",
        "Add ELEVENLABS_API_KEY for voice synthesis",
    ],
}

# Keys match the first line of each agent's user_message exactly
_KEY_MAP = {
    "idea": _MOCK_IDEA,
    "script": _MOCK_SCRIPT,
    "shots": _MOCK_SHOTS,
    "image_prompts": _MOCK_IMAGE_PROMPTS,
    "video_prompts": _MOCK_VIDEO_PROMPTS,
    "voice_lines": _MOCK_VOICE_LINES,
    "metadata": _MOCK_METADATA,
    "qa_report": _MOCK_QA,
}


class StubLLM(LLMProvider):
    """Returns deterministic mock JSON responses for dry-run mode."""

    def complete(self, system_prompt: str, user_message: str) -> str:
        # Each agent puts the step name as the first line of user_message
        first_line = user_message.split("\n")[0].strip().lower()
        if first_line in _KEY_MAP:
            return json.dumps(_KEY_MAP[first_line])
        # Fallback: substring search (less precise)
        combined = (system_prompt + " " + user_message).lower()
        for key, val in _KEY_MAP.items():
            if key in combined:
                return json.dumps(val)
        return json.dumps({"status": "stub", "message": "dry-run mock response"})
