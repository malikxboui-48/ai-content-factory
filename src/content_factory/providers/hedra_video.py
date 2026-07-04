"""Hedra Character-3 talking-head video provider.

Pattern (from hedra-labs/hedra-api-starter):
1. POST /assets to create asset records (image + audio)
2. POST /assets/{id}/upload to upload binaries
3. POST /generations to submit the Character-3 job
4. GET /generations/{id}/status to poll until complete
5. Download from status.download_url
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from ..utils.logging import get_logger

logger = get_logger(__name__)

# Character-3 model ID, hardcoded in the official starter as the default
HEDRA_CHARACTER3_MODEL_ID = "d1dd37a3-e39a-4854-a298-6510289f9cf2"


class HedraVideo:
    """Hedra Character-3 talking-head adapter."""

    def __init__(self):
        self.api_key = os.environ.get("HEDRA_API_KEY", "").strip()
        if not self.api_key:
            raise EnvironmentError("HEDRA_API_KEY is not set")
        self.base_url = os.environ.get("HEDRA_BASE_URL", "https://api.hedra.com/web-app/public").rstrip("/")
        self.model_id = os.environ.get("HEDRA_MODEL_ID", HEDRA_CHARACTER3_MODEL_ID).strip()
        self.aspect_ratio = os.environ.get("HEDRA_ASPECT_RATIO", "9:16").strip()
        self.resolution = os.environ.get("HEDRA_RESOLUTION", "720p").strip()

    def _headers(self, content_type: str | None = None) -> dict:
        h = {"x-api-key": self.api_key}
        if content_type:
            h["Content-Type"] = content_type
        return h

    @retry(
        retry=retry_if_exception_type((httpx.HTTPError, httpx.TimeoutException)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    def _upload_asset(self, path: Path, asset_type: str) -> str:
        """Create asset record and upload binary. Returns asset_id."""
        with httpx.Client(timeout=httpx.Timeout(120.0, connect=10.0)) as client:
            resp = client.post(
                f"{self.base_url}/assets",
                headers=self._headers("application/json"),
                json={"name": path.name, "type": asset_type},
            )
            if resp.status_code >= 400:
                raise RuntimeError(f"Hedra create asset {resp.status_code}: {resp.text[:300]}")
            asset_id = resp.json()["id"]

            with path.open("rb") as f:
                resp2 = client.post(
                    f"{self.base_url}/assets/{asset_id}/upload",
                    headers=self._headers(),
                    files={"file": (path.name, f)},
                )
                if resp2.status_code >= 400:
                    raise RuntimeError(f"Hedra upload {asset_type} {resp2.status_code}: {resp2.text[:300]}")

            logger.info(f"Hedra uploaded {asset_type}: {asset_id}")
            return asset_id

    def _submit(self, image_id: str, audio_id: str, text_prompt: str, duration_ms: int | None) -> str:
        payload = {
            "type": "video",
            "ai_model_id": self.model_id,
            "start_keyframe_id": image_id,
            "audio_id": audio_id,
            "generated_video_inputs": {
                "text_prompt": text_prompt,
                "resolution": self.resolution,
                "aspect_ratio": self.aspect_ratio,
            },
        }
        if duration_ms is not None:
            payload["generated_video_inputs"]["duration_ms"] = duration_ms

        with httpx.Client(timeout=httpx.Timeout(60.0, connect=10.0)) as client:
            resp = client.post(
                f"{self.base_url}/generations",
                headers=self._headers("application/json"),
                json=payload,
            )
            if resp.status_code >= 400:
                detail = ""
                try:
                    detail = resp.json()
                except Exception:
                    detail = resp.text[:500]
                raise RuntimeError(f"Hedra submit {resp.status_code}: {detail}")
            return resp.json()["id"]

    def _poll(self, generation_id: str, max_wait: int = 900) -> dict:
        start = time.time()
        with httpx.Client(timeout=30) as client:
            while True:
                resp = client.get(
                    f"{self.base_url}/generations/{generation_id}/status",
                    headers=self._headers(),
                )
                if resp.status_code >= 400:
                    raise RuntimeError(f"Hedra poll {resp.status_code}: {resp.text[:300]}")
                status = resp.json()
                state = status.get("status")
                if state == "complete":
                    return status
                if state == "error":
                    raise RuntimeError(f"Hedra job error: {status.get('error_message', status)}")
                if time.time() - start > max_wait:
                    raise TimeoutError(f"Hedra timeout after {max_wait}s")
                time.sleep(5)

    def generate(self, image_path: str | Path, audio_path: str | Path, text_prompt: str,
                 output_path: str | Path, duration_seconds: float | None = None) -> str:
        """Run the full Hedra Character-3 flow. Returns path to downloaded mp4."""
        ip = Path(image_path)
        ap = Path(audio_path)
        op = Path(output_path)
        op.parent.mkdir(parents=True, exist_ok=True)

        if not ip.exists() or ip.stat().st_size < 1024:
            raise FileNotFoundError(f"Image missing or too small: {image_path}")
        if not ap.exists() or ap.stat().st_size < 1024:
            raise FileNotFoundError(f"Audio missing or too small: {audio_path}")

        image_id = self._upload_asset(ip, "image")
        audio_id = self._upload_asset(ap, "audio")

        duration_ms = int(duration_seconds * 1000) if duration_seconds else None
        generation_id = self._submit(image_id, audio_id, text_prompt, duration_ms)
        logger.info(f"Hedra job submitted: {generation_id}")

        status = self._poll(generation_id)
        download_url = status.get("download_url") or status.get("url")
        if not download_url:
            raise RuntimeError(f"Hedra completed but no download URL: {status}")

        with httpx.Client(timeout=httpx.Timeout(600.0, connect=10.0)) as client:
            r = client.get(download_url)
            r.raise_for_status()
            op.write_bytes(r.content)

        logger.info(f"Hedra video generated: {op.name} ({len(r.content)} bytes)")
        return str(op)
