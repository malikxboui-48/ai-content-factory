"""Fal.ai Flux image provider (cheap, fast Flux Schnell by default)."""

from __future__ import annotations

import os
from pathlib import Path

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from .base import ImageProvider
from ..utils.logging import get_logger

logger = get_logger(__name__)


class FalFluxImage(ImageProvider):
    """Fal-hosted Flux. ~$0.003/img on Schnell, ~1-2s, reliable response shape."""

    def __init__(self):
        self.api_key = os.environ.get("FAL_KEY", "").strip()
        if not self.api_key:
            raise EnvironmentError("FAL_KEY is not set")
        self.model = os.environ.get("FAL_IMAGE_MODEL", "fal-ai/flux/schnell").strip()
        self.image_size = os.environ.get("FAL_IMAGE_SIZE", "portrait_16_9").strip()
        try:
            self.steps = int(os.environ.get("FAL_IMAGE_STEPS", "4"))
        except ValueError:
            self.steps = 4
        self.base_url = os.environ.get("FAL_BASE_URL", "https://fal.run").rstrip("/")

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
            "num_inference_steps": self.steps,
            "num_images": 1,
            "enable_safety_checker": True,
        }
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
        logger.info(f"Image generated: {path.name} ({len(r.content)} bytes, model={self.model})")
        return str(path)
