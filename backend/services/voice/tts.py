"""
Text-to-Speech Service
Dual implementation: ElevenLabs (premium) + Coqui TTS (local fallback)
"""
import asyncio
import base64
from typing import Optional, AsyncGenerator
from abc import ABC, abstractmethod
import aiohttp


class TTSProvider(ABC):
    @abstractmethod
    async def synthesize(self, text: str, voice_id: Optional[str] = None) -> bytes:
        pass

    @abstractmethod
    async def synthesize_streaming(self, text: str, voice_id: Optional[str] = None) -> AsyncGenerator[bytes, None]:
        pass

    @abstractmethod
    async def is_available(self) -> bool:
        pass


class ElevenLabsTTS(TTSProvider):
    def __init__(self, api_key: str, default_voice_id: str = "Ultron-Voice"):
        self.api_key = api_key
        self.default_voice_id = default_voice_id
        self._available_voices = []
        self._initialized = False

    async def _ensure_initialized(self):
        if not self._initialized and self.api_key:
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(
                        "https://api.elevenlabs.io/v1/voices",
                        headers={"xi-api-key": self.api_key}
                    ) as response:
                        if response.status == 200:
                            data = await response.json()
                            self._available_voices = data.get("voices", [])
                            self._initialized = True
            except Exception as e:
                print(f"Failed to initialize ElevenLabs: {e}")

    async def synthesize(self, text: str, voice_id: Optional[str] = None) -> bytes:
        await self._ensure_initialized()
        if not self.api_key:
            raise RuntimeError("ElevenLabs API key not configured")

        voice = voice_id or self.default_voice_id
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
                headers={"xi-api-key": self.api_key, "Content-Type": "application/json"},
                json={
                    "text": text,
                    "model_id": "eleven_multilingual_v2",
                    "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}
                }
            ) as response:
                if response.status != 200:
                    raise RuntimeError(f"ElevenLabs API error: {await response.text()}")
                return await response.read()

    async def synthesize_streaming(self, text: str, voice_id: Optional[str] = None) -> AsyncGenerator[bytes, None]:
        await self._ensure_initialized()
        voice = voice_id or self.default_voice_id
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"https://api.elevenlabs.io/v1/text-to-speech/{voice}/stream",
                headers={"xi-api-key": self.api_key, "Content-Type": "application/json"},
                json={
                    "text": text,
                    "model_id": "eleven_multilingual_v2",
                    "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}
                }
            ) as response:
                if response.status != 200:
                    raise RuntimeError(f"ElevenLabs streaming error: {response.status}")
                async for chunk in response.content.iter_chunked(4096):
                    yield chunk

    async def is_available(self) -> bool:
        await self._ensure_initialized()
        return self._initialized and len(self._available_voices) > 0


class CoquiTTS(TTSProvider):
    def __init__(self, model_name: str = "tts_models/en/ljspeech/tacotron2-DDC"):
        self.model_name = model_name
        self.synthesizer = None
        self._initialized = False

    async def _ensure_model(self):
        if not self._initialized:
            try:
                from TTS.api import TTS
                import torch
                device = "cuda" if torch.cuda.is_available() else "cpu"
                loop = asyncio.get_event_loop()
                self.synthesizer = await loop.run_in_executor(
                    None, lambda: TTS(model_name=self.model_name).to(device)
                )
                self._initialized = True
                print(f"Coqui TTS loaded on {device}")
            except ImportError:
                print("Coqui TTS not installed. Install with: pip install coqui-tts")
            except Exception as e:
                print(f"Failed to load Coqui TTS model: {e}")

    async def synthesize(self, text: str, voice_id: Optional[str] = None) -> bytes:
        await self._ensure_model()
        if not self.synthesizer:
            raise RuntimeError("Coqui TTS model not loaded")

        import numpy as np
        loop = asyncio.get_event_loop()
        output_wav = await loop.run_in_executor(None, lambda: self.synthesizer.tts(text=text))
        return (output_wav * 32767).astype(np.int16).tobytes()

    async def synthesize_streaming(self, text: str, voice_id: Optional[str] = None) -> AsyncGenerator[bytes, None]:
        audio_bytes = await self.synthesize(text, voice_id)
        chunk_size = 4096
        for i in range(0, len(audio_bytes), chunk_size):
            yield audio_bytes[i:i + chunk_size]

    async def is_available(self) -> bool:
        await self._ensure_model()
        return self._initialized and self.synthesizer is not None


class TTSService:
    """Unified TTS service with automatic fallback"""

    def __init__(
        self,
        elevenlabs_api_key: Optional[str] = None,
        default_voice_id: str = "Ultron-Voice",
        use_local_first: bool = False
    ):
        self.use_local_first = use_local_first
        self.elevenlabs = ElevenLabsTTS(elevenlabs_api_key, default_voice_id) if elevenlabs_api_key else None
        self.coqui = CoquiTTS()
        self._primary: Optional[TTSProvider] = None

    async def initialize(self):
        if self.use_local_first:
            if await self.coqui.is_available():
                self._primary = self.coqui
                print("Using local Coqui TTS")
                return

        if self.elevenlabs and await self.elevenlabs.is_available():
            self._primary = self.elevenlabs
            print("Using ElevenLabs TTS")
            return

        if await self.coqui.is_available():
            self._primary = self.coqui
            print("Using local Coqui TTS (fallback)")
            return

        raise RuntimeError("No TTS provider available")

    async def synthesize(self, text: str, voice_id: Optional[str] = None) -> bytes:
        if not self._primary:
            await self.initialize()
        try:
            return await self._primary.synthesize(text, voice_id)
        except Exception as e:
            print(f"Primary TTS failed: {e}, trying fallback...")
            if self._primary == self.elevenlabs and await self.coqui.is_available():
                self._primary = self.coqui
                return await self.coqui.synthesize(text, voice_id)
            elif self._primary == self.coqui and self.elevenlabs and await self.elevenlabs.is_available():
                self._primary = self.elevenlabs
                return await self.elevenlabs.synthesize(text, voice_id)
            raise RuntimeError(f"All TTS providers failed: {e}")

    async def synthesize_streaming(self, text: str, voice_id: Optional[str] = None) -> AsyncGenerator[bytes, None]:
        if not self._primary:
            await self.initialize()
        async for chunk in self._primary.synthesize_streaming(text, voice_id):
            yield chunk

    def get_provider_name(self) -> str:
        if self._primary == self.elevenlabs:
            return "ElevenLabs"
        elif self._primary == self.coqui:
            return "Coqui"
        return "Unknown"
