"""Full cognitive services for the Chat Gateway.

All via the sovereign Azure OpenAI / Cognitive Services deployment (auth mirrors
the LLM client). FAIL-CLOSED: a non-2xx response raises rather than fabricating
audio / text / images.

  * TTS   — gpt-4o-mini-tts  -> /audio/speech          (returns MP3 bytes)
  * STT   — whisper          -> /audio/transcriptions   (returns text)
  * image — gpt-image-2       -> /images/generations      (returns b64 PNG)
                                on the vantis-foundry account (dall-e-3 retired)
  * embed — text-embedding-3-large -> /embeddings        (returns vector)
"""
from __future__ import annotations

import base64

import httpx

from .azure_auth import azure_openai_headers
from .config import Settings


class CognitiveError(RuntimeError):
    """Raised when a cognitive-services call fails."""


class CognitiveClient:
    def __init__(self, settings: Settings) -> None:
        self._s = settings

    def _url(self, deployment: str, verb: str, endpoint: str | None = None) -> str:
        s = self._s
        base = endpoint or s.azure_openai_endpoint
        return (
            f"{base}/openai/deployments/{deployment}/{verb}"
            f"?api-version={s.azure_openai_api_version}"
        )

    async def synthesize_speech(self, client: httpx.AsyncClient, text: str, voice: str | None = None) -> bytes:
        clean = (text or "").strip()
        if not clean:
            raise CognitiveError("tts: empty text")
        s = self._s
        url = self._url(s.tts_deployment, "audio/speech")
        headers = {**azure_openai_headers(s), "Content-Type": "application/json"}
        body = {
            "model": s.tts_deployment,
            "input": clean[:4000],
            "voice": voice or s.tts_voice,
            "response_format": "mp3",
        }
        resp = await client.post(url, headers=headers, json=body, timeout=60.0)
        if resp.status_code >= 400:
            raise CognitiveError(f"tts HTTP {resp.status_code}: {resp.text[:300]}")
        return resp.content

    async def transcribe(self, client: httpx.AsyncClient, audio: bytes, mime_type: str, filename: str) -> str:
        if not audio:
            raise CognitiveError("stt: empty audio")
        s = self._s
        url = self._url(s.stt_deployment, "audio/transcriptions")
        headers = azure_openai_headers(s)  # multipart -> let httpx set content-type
        files = {"file": (filename or "clip.webm", audio, mime_type or "audio/webm")}
        data = {"model": s.stt_deployment}
        resp = await client.post(url, headers=headers, files=files, data=data, timeout=120.0)
        if resp.status_code >= 400:
            raise CognitiveError(f"stt HTTP {resp.status_code}: {resp.text[:300]}")
        return (resp.json().get("text") or "").strip()

    async def generate_image(
        self,
        client: httpx.AsyncClient,
        prompt: str,
        size: str = "1024x1024",
        quality: str = "standard",
    ) -> str:
        clean = (prompt or "").strip()
        if not clean:
            raise CognitiveError("image: empty prompt")
        s = self._s
        url = self._url(
            s.image_deployment, "images/generations", endpoint=s.azure_image_endpoint
        )
        if s.azure_image_api_key:
            headers = {"api-key": s.azure_image_api_key, "Content-Type": "application/json"}
        else:
            headers = {**azure_openai_headers(s), "Content-Type": "application/json"}
        # gpt-image accepts low|medium|high|auto; legacy dall-e "standard" maps
        # to auto. response_format is not a gpt-image parameter (it always
        # returns b64_json), so it is intentionally omitted.
        gpt_image_quality = quality if quality in {"low", "medium", "high", "auto"} else "auto"
        body = {
            "model": s.image_deployment,
            "prompt": clean[:4000],
            "size": size,
            "n": 1,
            "quality": gpt_image_quality,
        }
        resp = await client.post(url, headers=headers, json=body, timeout=180.0)
        if resp.status_code >= 400:
            raise CognitiveError(f"image HTTP {resp.status_code}: {resp.text[:300]}")
        data = resp.json().get("data") or []
        if not data:
            raise CognitiveError("image: no data returned")
        entry = data[0]
        b64 = entry.get("b64_json")
        if b64:
            return b64
        # Some deployments return a URL instead of inline base64: fetch + encode.
        img_url = entry.get("url")
        if img_url:
            img = await client.get(img_url, timeout=60.0)
            img.raise_for_status()
            return base64.b64encode(img.content).decode("ascii")
        raise CognitiveError("image: neither b64_json nor url present")

    async def embed(self, client: httpx.AsyncClient, text: str) -> list[float]:
        clean = (text or "").strip()
        if not clean:
            raise CognitiveError("embed: empty text")
        s = self._s
        url = self._url(s.embedding_deployment, "embeddings")
        headers = {**azure_openai_headers(s), "Content-Type": "application/json"}
        resp = await client.post(url, headers=headers, json={"input": clean}, timeout=60.0)
        if resp.status_code >= 400:
            raise CognitiveError(f"embed HTTP {resp.status_code}: {resp.text[:300]}")
        vec = (resp.json().get("data") or [{}])[0].get("embedding")
        if not isinstance(vec, list):
            raise CognitiveError("embed: no embedding returned")
        return vec
