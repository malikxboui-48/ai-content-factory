"""Fal.ai Kling image-to-video provider."""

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


class FalKlingVideo(VideoProvider):
    """Fal-hosted Kling image-to-video. v1.6 standard ~$0.30 per 5s clip."""

    def __init__(self):
        self.api_key = os.environ.get("FAL_KEY", "").strip()
        if not self.api_key:
            raise EnvironmentError("FAL_KEY is not set")
        self.model = os.environ.get(
            "FAL_VIDEO_MODEL",
            "fal-ai/kling-video/v1.6/standard/image-to-video",
        ).strip()
        self.aspect_ratio = os.environ.get("FAL_VIDEO_ASPECT_RATIO", "9:16").strip()
        self.duration = os.environ.get("FAL_VIDEO_DURATION", "5").strip()
        self.queue_url = os.environ.get("FAL_QUEUE_URL", "https://queue.fal.run").rstrip("/")

    def _to_data_url(self, path: Path) -> str:
        b = path.read_bytes()
        return "data:image/png;base64," + base64.b64encode(b).decode("ascii")

    @retry(
        retry=retry_if_exception_type((httpx.HTTPError, httpx.TimeoutException)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    def _submit(self, prompt: str, image_data_url: str) -> dict:
        """Submit Kling job, return full submit response which contains status_url and response_url."""
        headers = {
            "Authorization": f"Key {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "prompt": prompt,
            "image_url": image_data_url,
            "duration": self.duration,
            "aspect_ratio": self.aspect_ratio,
        }
        with httpx.Client(timeout=httpx.Timeout(120.0, connect=10.0)) as client:
            resp = client.post(f"{self.queue_url}/{self.model}", headers=headers, json=payload)
            if resp.status_code >= 400:
                detail = ""
                try:
                    detail = resp.json()
                except Exception:
                    detail = resp.text[:500]
                raise httpx.HTTPStatusError(
                    f"Fal Kling submit {resp.status_code}: {detail}",
                    request=resp.request, response=resp,
                )
            return resp.json()

    def _poll(self, submit_response: dict, max_wait: int = 600) -> dict:
        headers = {"Authorization": f"Key {self.api_key}"}
        status_url = submit_response.get("status_url")
        response_url = submit_response.get("response_url")
        if not status_url or not response_url:
            raise RuntimeError(f"Submit response missing polling URLs: {submit_response}")
        start = time.time()
        with httpx.Client(timeout=30) as client:
            while True:
                resp = client.get(status_url, headers=headers)
                if resp.status_code >= 400:
                    detail = ""
                    try:
                        detail = resp.json()
                    except Exception:
                        detail = resp.text[:300]
                    raise httpx.HTTPStatusError(
                        f"Fal Kling poll {resp.status_code}: {detail}",
                        request=resp.request, response=resp,
                    )
                status = resp.json()
                state = status.get("status")
                if state == "COMPLETED":
                    res = client.get(response_url, headers=headers)
                    res.raise_for_status()
                    return res.json()
                if state in ("FAILED", "CANCELED"):
                    raise RuntimeError(f"Fal Kling job {state}: {status}")
                if time.time() - start > max_wait:
                    raise TimeoutError(f"Fal Kling timeout after {max_wait}s")
                time.sleep(10)

    def generate(self, image_path: str, video_prompt: str, shot_id: str, output_dir: Path) -> str:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        path = output_dir / f"{shot_id}.mp4"
        ip = Path(image_path)
        if not ip.exists() or ip.stat().st_size < 1024:
            raise FileNotFoundError(f"Image missing or too small for video shot: {image_path}")
        data_url = self._to_data_url(ip)
        try:
            submit_resp = self._submit(video_prompt, data_url)
            request_id = submit_resp.get("request_id", "?")
            logger.info(f"Fal Kling job submitted: {request_id} for shot {shot_id} (model={self.model})")
            result = self._poll(submit_resp)
        except Exception as e:
            logger.error(f"Fal Kling gen failed for {shot_id}: {str(e)[:300]}")
            raise
        video_url = (result.get("video") or {}).get("url")
        if not video_url:
            raise RuntimeError(f"No video URL in Fal response: {result}")
        with httpx.Client(timeout=httpx.Timeout(600.0, connect=10.0)) as client:
            r = client.get(video_url)
            r.raise_for_status()
            path.write_bytes(r.content)
        logger.info(f"Video generated: {path.name} ({len(r.content)} bytes)")
        return str(path)
