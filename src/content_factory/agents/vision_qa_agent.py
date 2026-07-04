"""Vision QA agent — verifies AI-generated images against a strict checklist.

Uses Claude Sonnet 4.5 via OpenRouter's multimodal endpoint.
Downscales images to max 1024px + re-encodes as JPEG for OpenRouter size limit.
Supports a fallback image provider on the final retry attempt.
"""

from __future__ import annotations

import base64
import io
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from ..utils.logging import get_logger

logger = get_logger(__name__)


@dataclass
class QaResult:
    verdict: str
    issues: List[str] = field(default_factory=list)
    prompt_addition: str = ""


class QaFailedException(RuntimeError):
    pass


CHECKLIST = """You are a strict QA reviewer for AI-generated images used in professional social media ads. Return JSON ONLY, no prose.

## FAIL if ANY of these

1. TEXT LEGIBILITY. Any visible text on signs, banners, price tags, packaging, product boxes, product labels, or clothing must be EITHER completely legible correct real words OR fully blurred/out-of-focus so no letter shapes are recognizable. Half-legible gibberish is a FAIL. Examples that would fail: "HUIS CITY", "SUMMES", "CLAMANCE", "DVDs 50% 52%", "RENT CITY", partial words missing letters, misspelled brand names, made-up-looking words.

2. ANATOMY. If people or hands are visible: 5 fingers per hand, correct limb counts, no fingers merged with objects, no floating body parts, no bodies clipping through objects, no extra hands.

3. PROMPT MATCH. Scene must match the intent below. Wrong era, wrong subject, wrong setting = FAIL.

4. COMPOSITION. Framed reasonably for 9:16 vertical. Subject not awkwardly cropped, not empty, not off-center unless intent asks for it.

## Output format (JSON only)

{
  "verdict": "pass" or "fail",
  "issues": ["concrete issue 1", "concrete issue 2"],
  "prompt_addition": "concise text to append to the image prompt on retry, targeting the failure. Empty string if pass."
}

## Prompt intent

{{INTENT}}
"""


class VisionQaAgent:
    def __init__(self):
        self.api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
        if not self.api_key:
            raise EnvironmentError("OPENROUTER_API_KEY not set")
        self.base_url = os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
        self.model = os.environ.get("OPENROUTER_QA_MODEL", "anthropic/claude-sonnet-4.5").strip()
        self.max_side = int(os.environ.get("OPENROUTER_QA_MAX_IMAGE_SIDE", "1024"))

    def _encode_image(self, image_path: Path) -> str:
        try:
            from PIL import Image
        except ImportError:
            logger.warning("Pillow not installed; sending raw image which may be too large")
            data = image_path.read_bytes()
            mime = "image/jpeg" if image_path.suffix.lower() in (".jpg", ".jpeg") else "image/png"
            return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"

        img = Image.open(image_path)
        if img.mode != "RGB":
            img = img.convert("RGB")
        w, h = img.size
        if max(w, h) > self.max_side:
            ratio = self.max_side / max(w, h)
            img = img.resize((int(w * ratio), int(h * ratio)), Image.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=85, optimize=True)
        data = buf.getvalue()
        logger.info(f"[qa] resized {image_path.name} {w}x{h} -> {img.size[0]}x{img.size[1]}, {len(data)/1024:.0f}KB")
        return f"data:image/jpeg;base64,{base64.b64encode(data).decode('ascii')}"

    def _parse(self, raw: str) -> QaResult:
        raw = raw.strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```(?:json)?\s*", "", raw)
            raw = re.sub(r"\s*```\s*$", "", raw)
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError:
            m = re.search(r"\{.*\}", raw, re.DOTALL)
            if not m:
                logger.error(f"QA output not JSON-parseable: {raw[:300]}")
                return QaResult("fail", ["QA output was not JSON"], "")
            candidate = m.group()
            try:
                obj = json.loads(candidate)
            except json.JSONDecodeError:
                try:
                    from json_repair import repair_json
                    obj = json.loads(repair_json(candidate))
                except Exception:
                    logger.error(f"QA JSON un-repairable: {raw[:300]}")
                    return QaResult("fail", ["QA output un-repairable"], "")
        return QaResult(
            verdict=str(obj.get("verdict", "fail")).lower().strip(),
            issues=list(obj.get("issues", [])),
            prompt_addition=str(obj.get("prompt_addition", "")).strip(),
        )

    @retry(
        retry=retry_if_exception_type((httpx.HTTPError, httpx.TimeoutException)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    def verify(self, image_path, prompt_intent: str) -> QaResult:
        image_path = Path(image_path)
        checklist = CHECKLIST.replace("{{INTENT}}", prompt_intent)
        image_url = self._encode_image(image_path)
        body = {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": checklist},
                        {"type": "image_url", "image_url": {"url": image_url}},
                    ],
                }
            ],
            "max_tokens": 500,
        }
        with httpx.Client(timeout=httpx.Timeout(90.0, connect=10.0)) as client:
            r = client.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json=body,
            )
            if r.status_code >= 400:
                logger.error(f"OpenRouter QA [{r.status_code}]: {r.text[:800]}")
                r.raise_for_status()
            data = r.json()
        raw = data["choices"][0]["message"]["content"]
        return self._parse(raw)


def generate_image_with_qa(
    image_gen,
    qa_agent: VisionQaAgent,
    prompt: str,
    negative: str,
    shot_id: str,
    output_dir: Path,
    max_retries: int = 2,
    fallback_image_gen=None,
) -> str:
    """Generate an image with QA retry loop.

    - Manual accept: if <shot_id>_accepted.png exists in output_dir, use it and skip QA.
    - Retry loop: attempts 1..(max_retries) use primary image_gen with progressively-appended tweaks.
    - Fallback tier: if fallback_image_gen is provided, the FINAL attempt uses it instead of the primary.
    - Halt: raises QaFailedException if all attempts fail.
    """
    # Manual override
    for name in [f"{shot_id}_accepted.png", f"{shot_id}_final.png"]:
        candidate = output_dir / name
        if candidate.exists():
            logger.info(f"[qa] {shot_id}: using manually accepted {candidate.name}")
            return str(candidate)

    tweak = ""
    last_issues: List[str] = []
    for attempt in range(max_retries + 1):
        use_fallback = (attempt == max_retries) and (fallback_image_gen is not None)
        active_gen = fallback_image_gen if use_fallback else image_gen
        provider_label = "FALLBACK" if use_fallback else "PRIMARY"
        full_prompt = prompt if not tweak else f"{prompt} {tweak}".strip()
        logger.info(f"[qa] {shot_id} attempt {attempt+1}/{max_retries+1} ({provider_label})")
        img_path = active_gen.generate(full_prompt, negative, f"{shot_id}_a{attempt+1}", output_dir)
        result = qa_agent.verify(img_path, prompt)
        if result.verdict == "pass":
            logger.info(f"[qa] {shot_id} PASSED on attempt {attempt+1} ({provider_label})")
            return img_path
        last_issues = result.issues
        logger.warning(f"[qa] {shot_id} FAILED attempt {attempt+1} ({provider_label}): issues={result.issues} tweak='{result.prompt_addition}'")
        if result.prompt_addition:
            tweak = (tweak + " " + result.prompt_addition).strip()
    raise QaFailedException(f"{shot_id} failed QA after {max_retries+1} attempts. Issues: {last_issues}")
