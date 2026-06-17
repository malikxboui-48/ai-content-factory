"""OpenRouter image provider via /chat/completions with image modality."""

from __future__ import annotations

import base64
import os
import re
from pathlib import Path

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from .base import ImageProvider
from ..utils.logging import get_logger

logger = get_logger(__name__)


def _extract_image_data(data: dict) -> str:
    """Find an image URL or base64 data anywhere in the OpenRouter response.

    Returns a data: URL or an https: URL. Both work with the downloader.
    """
    def _normalize(url):
        if not url:
            return None
        if isinstance(url, str):
            if url.startswith("data:") or url.startswith("http"):
                return url
            # Raw base64
            return f"data:image/png;base64,{url}"
        return None

    msg = (data.get("choices") or [{}])[0].get("message", {}) or {}

    # Shape 1: message.images[].image_url.url
    for img in (msg.get("images") or []):
        if not isinstance(img, dict):
            continue
        url = ((img.get("image_url") or {}).get("url")
               or img.get("url")
               or img.get("b64_json"))
        n = _normalize(url)
        if n:
            return n

    # Shape 2: message.content is a list with image blocks
    content = msg.get("content")
    if isinstance(content, list):
        for block in content:
            if not isinstance(block, dict):
                continue
            for slot_name in ("image_url", "image", "result"):
                slot = block.get(slot_name)
                if isinstance(slot, dict):
                    n = _normalize(slot.get("url") or slot.get("b64_json"))
                    if n:
                        return n
                elif isinstance(slot, str):
                    n = _normalize(slot)
                    if n:
                        return n

    # Shape 3: top-level output array (OpenAI responses-v1 style)
    for item in (data.get("output") or []):
        if not isinstance(item, dict):
            continue
        if item.get("type") == "image_generation_call":
            n = _normalize(item.get("result") or item.get("b64_json"))
            if n:
                return n
        for slot_name in ("image", "image_url"):
            slot = item.get(slot_name)
            if isinstance(slot, dict):
                n = _normalize(slot.get("url") or slot.get("b64_json"))
                if n:
                    return n
        sub_content = item.get("content")
        if isinstance(sub_content, list):
            for sub in sub_content:
                if not isinstance(sub, dict):
                    continue
                for slot_name in ("image_url", "image"):
                    slot = sub.get(slot_name)
                    if isinstance(slot, dict):
                        n = _normalize(slot.get("url") or slot.get("b64_json"))
                        if n:
                            return n

    raise RuntimeError(
        f"No image in response. data keys={list(data.keys())}, "
        f"message keys={list(msg.keys())}, "
        f"output items={len(data.get('output') or [])}"
    )


class OpenRouterImage(ImageProvider):
    def __init__(self):
        self.api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
        if not self.api_key:
            raise EnvironmentError("OPENROUTER_API_KEY is not set")
        self.base_url = os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
        self.model = os.environ.get("OPENROUTER_IMAGE_MODEL", "google/gemini-3.1-flash-image-preview").strip()
        self.aspect_ratio = os.environ.get("OPENROUTER_IMAGE_ASPECT_RATIO", "9:16").strip()
        self.image_size = os.environ.get("OPENROUTER_IMAGE_SIZE", "1K").strip()
        self.modalities = [m.strip() for m in os.environ.get("OPENROUTER_IMAGE_MODALITIES", "image,text").split(",") if m.strip()]

    @retry(
        retry=retry_if_exception_type((httpx.HTTPError, httpx.TimeoutException)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    def _post(self, prompt: str) -> str:
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "modalities": self.modalities,
            "image_config": {"aspect_ratio": self.aspect_ratio, "image_size": self.image_size},
        }
        with httpx.Client(timeout=httpx.Timeout(240.0, connect=10.0)) as client:
            resp = client.post(f"{self.base_url}/chat/completions", headers=headers, json=payload)
            if resp.status_code >= 400:
                detail = ""
                try:
                    detail = resp.json()
                except Exception:
                    detail = resp.text[:500]
                raise httpx.HTTPStatusError(
                    f"OpenRouter image {resp.status_code}: {detail}",
                    request=resp.request, response=resp,
                )
            return _extract_image_data(resp.json())

    def generate(self, prompt: str, negative_prompt: str, shot_id: str, output_dir: Path) -> str:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        path = output_dir / f"{shot_id}.png"
        full = prompt if not negative_prompt else f"{prompt}\n\nAvoid: {negative_prompt}"
        try:
            url = self._post(full)
        except Exception as e:
            logger.error(f"OpenRouter image gen failed for {shot_id}: {str(e)[:300]}")
            raise
        m = re.match(r"data:image/[^;]+;base64,(.+)", url)
        if m:
            path.write_bytes(base64.b64decode(m.group(1)))
        else:
            with httpx.Client(timeout=60) as client:
                r = client.get(url)
                r.raise_for_status()
                path.write_bytes(r.content)
        logger.info(f"Image generated: {path.name} ({path.stat().st_size} bytes, model={self.model})")
        return str(path)
