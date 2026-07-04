"""Fal GPT Image provider — highest text-rendering accuracy per 2026 benchmarks.

Uses Fal.ai's fal-ai/gpt-image-1/text-to-image endpoint (OpenAI's GPT Image
underlying model, hosted on Fal). Renders legible text ~99% of the time.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from .base import ImageProvider
from ..utils.logging import get_logger

logger = get_logger(__name__)


class FalGptImage(ImageProvider):
    def __init__(self):
        self.api_key = os.environ.get("FAL_KEY", "").strip()
        if not self.api_key:
            raise EnvironmentError("FAL_KEY not set")
        self.endpoint = os.environ.get(
            "FAL_GPT_IMAGE_ENDPOINT",
            "https://fal.run/fal-ai/gpt-image-1/text-to-image",
        )
        self.quality = os.environ.get("FAL_GPT_IMAGE_QUALITY", "high")
        self.image_size = os.environ.get("FAL_GPT_IMAGE_SIZE", "portrait_16_9")

    @retry(
        retry=retry_if_exception_type((httpx.HTTPError, httpx.TimeoutException)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    def generate(self, prompt: str, negative: str, shot_id: str, output_dir) -> str:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # gpt-image-1 doesn't take a separate negative prompt.
        # Bake exclusions into the positive prompt as constraints.
        final_prompt = prompt
        if negative:
            final_prompt = f"{prompt}. Do not include: {negative}"
        final_prompt = final_prompt[:4000]  # OpenAI hard limit

        body = {
            "prompt": final_prompt,
            "image_size": self.image_size,
            "quality": self.quality,
            "num_images": 1,
        }
        headers = {
            "Authorization": f"Key {self.api_key}",
            "Content-Type": "application/json",
        }

        with httpx.Client(timeout=httpx.Timeout(300.0, connect=30.0)) as client:
            r = client.post(self.endpoint, headers=headers, json=body)
            if r.status_code >= 400:
                logger.error(f"Fal GPT Image [{r.status_code}]: {r.text[:800]}")
                r.raise_for_status()
            data = r.json()

        images = data.get("images") or []
        if not images:
            raise RuntimeError(f"Fal GPT Image returned no images: {data}")
        image_url = images[0].get("url")
        if not image_url:
            raise RuntimeError(f"Fal GPT Image response missing url: {images[0]}")

        with httpx.Client(timeout=60.0) as client:
            img_r = client.get(image_url)
            img_r.raise_for_status()

        path = output_dir / f"{shot_id}.png"
        path.write_bytes(img_r.content)
        logger.info(f"GPT Image generated: {path.name} ({len(img_r.content)} bytes, quality={self.quality})")
        return str(path)

