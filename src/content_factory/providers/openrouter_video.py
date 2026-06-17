"""OpenRouter video provider via async /videos endpoint."""

from __future__ import annotations

import base64
import os
import time
from pathlib import Path

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from .base import VideoProvider
from ..utils.logging import get_logger

logger = get_logger(__name__)


class OpenRouterVideo(VideoProvider):
    def __init__(self):
        self.api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
        if not self.api_key:
            raise EnvironmentError("OPENROUTER_API_KEY is not set")
        self.base_url = os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
        self.model = os.environ.get("OPENROUTER_VIDEO_MODEL", "kwaivgi/kling-video-o1").strip()
        self.aspect_ratio = os.environ.get("OPENROUTER_VIDEO_ASPECT_RATIO", "9:16").strip()
        self.resolution = os.environ.get("OPENROUTER_VIDEO_RESOLUTION", "720p").strip()
        try:
            self.duration = int(os.environ.get("OPENROUTER_VIDEO_DURATION", "5"))
        except ValueError:
            self.duration = 5

    def _to_data_url(self, path: Path) -> str:
        b = path.read_bytes()
        return "data:image/png;base64," + base64.b64encode(b).decode("ascii")

    @retry(
        retry=retry_if_exception_type((httpx.HTTPError, httpx.TimeoutException)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    def _submit(self, prompt: str, image_data_url: str):
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        payload = {
            "model": self.model,
            "prompt": prompt,
            "aspect_ratio": self.aspect_ratio,
            "resolution": self.resolution,
            "duration": self.duration,
            "frame_images": [{
                "type": "image_url",
                "image_url": {"url": image_data_url},
                "frame_type": "first_frame",
            }],
        }
        with httpx.Client(timeout=httpx.Timeout(120.0, connect=10.0)) as client:
            resp = client.post(f"{self.base_url}/videos", headers=headers, json=payload)
            if resp.status_code >= 400:
                detail = ""
                try:
                    detail = resp.json()
                except Exception:
                    detail = resp.text[:500]
                raise httpx.HTTPStatusError(
                    f"OpenRouter video submit {resp.status_code}: {detail}",
                    request=resp.request, response=resp,
                )
            data = resp.json()
            return data["id"], data["polling_url"]

    def _poll(self, polling_url: str, max_wait: int = 900) -> dict:
        headers = {"Authorization": f"Bearer {self.api_key}"}
        start = time.time()
        with httpx.Client(timeout=30) as client:
            while True:
                resp = client.get(polling_url, headers=headers)
                if resp.status_code >= 400:
                    raise httpx.HTTPStatusError(
                        f"OpenRouter video poll {resp.status_code}: {resp.text[:300]}",
                        request=resp.request, response=resp,
                    )
                status = resp.json()
                state = status.get("status")
                if state == "completed":
                    return status
                if state in ("failed", "cancelled", "expired"):
                    raise RuntimeError(f"Video job {state}: {status.get('error')}")
                if time.time() - start > max_wait:
                    raise TimeoutError(f"Video timeout after {max_wait}s")
                time.sleep(15)

    def generate(self, image_path: str, video_prompt: str, shot_id: str, output_dir: Path) -> str:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        path = output_dir / f"{shot_id}.mp4"
        ip = Path(image_path)
        if not ip.exists() or ip.stat().st_size < 1024:
            raise FileNotFoundError(f"Image missing or too small for video shot: {image_path}")
        data_url = self._to_data_url(ip)
        try:
            job_id, polling_url = self._submit(video_prompt, data_url)
            logger.info(f"Video job submitted: {job_id} for shot {shot_id} (model={self.model})")
            status = self._poll(polling_url)
        except Exception as e:
            logger.error(f"OpenRouter video gen failed for {shot_id}: {e}")
            raise
        urls = status.get("unsigned_urls") or []
        if not urls:
            raise RuntimeError(f"No video URL in completed status: {status}")
        headers = {"Authorization": f"Bearer {self.api_key}"}
        with httpx.Client(timeout=httpx.Timeout(600.0, connect=10.0)) as client:
            r = client.get(urls[0], headers=headers)
            r.raise_for_status()
            path.write_bytes(r.content)
        logger.info(f"Video generated: {path.name} ({len(r.content)} bytes)")
        return str(path)
