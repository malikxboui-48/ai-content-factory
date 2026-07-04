"""Fal.ai Flux/Recraft image provider (cheap, fast, reliable response shape).

Set FAL_IMAGE_SEED for visual consistency across shots in a run.
Auto-truncates the combined prompt to 1000 chars for models like Recraft v3.
"""

from __future__ import annotations

import os
from pathlib import Path

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from .base import ImageProvider
from ..utils.logging import get_logger

logger = get_logger(__name__)


# Models that have a hard prompt char limit. Empirically Recraft v3 caps at 1000.
PROMPT_LIMIT_BY_MODEL_PREFIX = {
    "fal-ai/recraft": 990,  # leave 10 char buffer
}


class FalFluxImage(ImageProvider):
    def __init__(self):
        self.api_key = os.environ.get("FAL_KEY", "").strip()
        if not self.api_key:
            raise EnvironmentError("FAL_KEY is not set")
        self.model = os.environ.get("FAL_IMAGE_MODEL", "fal-ai/flux/schnell").strip()
        self.image_size = os.environ.get("FAL_IMAGE_SIZE", "portrait_16_9").strip()
        steps_env = os.environ.get("FAL_IMAGE_STEPS", "").strip()
        try:
            self.steps = int(steps_env) if steps_env else None
        except ValueError:
            self.steps = None
        self.base_url = os.environ.get("FAL_BASE_URL", "https://fal.run").rstrip("/")
        seed_env = os.environ.get("FAL_IMAGE_SEED", "").strip()
        try:
            self.seed = int(seed_env) if seed_env else None
        except ValueError:
            self.seed = None
        self.prompt_limit = self._prompt_limit_for(self.model)

    def _prompt_limit_for(self, model: str) -> int | None:
        for prefix, limit in PROMPT_LIMIT_BY_MODEL_PREFIX.items():
            if model.startswith(prefix):
                return limit
        return None

    def _truncate_prompt(self, prompt: str) -> str:
        if self.prompt_limit is None or len(prompt) <= self.prompt_limit:
            return prompt
        truncated = prompt[:self.prompt_limit].rstrip(", ;:\n")
        logger.warning(
            f"Prompt {len(prompt)} chars > {self.prompt_limit} limit for {self.model}; truncating"
        )
        return truncated

    @retry(
        retry=retry_if_exception_type((httpx.HTTPError, httpx.TimeoutException)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    def _post(self, prompt: str) -> str:
        headers = {
            "Authorization": f"Key {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "prompt": prompt,
            "image_size": self.image_size,
            "num_images": 1,
            "enable_safety_checker": True,
        }
        if self.steps is not None:
            payload["num_inference_steps"] = self.steps
        if self.seed is not None:
            payload["seed"] = self.seed
        with httpx.Client(timeout=httpx.Timeout(120.0, connect=10.0)) as client:
            resp = client.post(f"{self.base_url}/{self.model}", headers=headers, json=payload)
            if resp.status_code >= 400:
                detail = ""
                try:
                    detail = resp.json()
                except Exception:
                    detail = resp.text[:500]
                raise httpx.HTTPStatusError(
                    f"Fal {resp.status_code}: {detail}",
                    request=resp.request, response=resp,
                )
            data = resp.json()
            images = data.get("images") or []
            if not images:
                raise RuntimeError(f"No images in Fal response: {data}")
            return images[0]["url"]

    def generate(self, prompt: str, negative_prompt: str, shot_id: str, output_dir: Path) -> str:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        path = output_dir / f"{shot_id}.png"

        # For models with a hard char limit (Recraft v3), the positive alone is usually
        # plenty - skip the appended Avoid: block to save chars and reduce noise.
        if self.prompt_limit is not None:
            full = self._truncate_prompt(prompt)
        else:
            full = prompt if not negative_prompt else f"{prompt}\n\nAvoid: {negative_prompt}"

        try:
            url = self._post(full)
        except Exception as e:
            logger.error(f"Fal image gen failed for {shot_id}: {str(e)[:300]}")
            raise
        with httpx.Client(timeout=60) as client:
            r = client.get(url)
            r.raise_for_status()
            path.write_bytes(r.content)
        logger.info(f"Image generated: {path.name} ({len(r.content)} bytes, model={self.model}, seed={self.seed}, chars={len(full)})")
        return str(path)
