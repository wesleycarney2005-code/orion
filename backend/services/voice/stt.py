"""
Speech-to-Text Service
Dual implementation: Deepgram (cloud) + Whisper.cpp (local fallback)
"""
import asyncio
import base64
from typing import Optional, AsyncGenerator
from abc import ABC, abstractmethod
import aiohttp
from deepgram import DeepgramClient, DeepgramClientOptions, PrerecordedOptions, Source


class STTProvider(ABC):
    """Abstract base class for STT providers"""
    
    @abstractmethod
    async def transcribe(self, audio_data: bytes, sample_rate: int = 16000) -> str:
        """Transcribe audio to text"""
        pass
    
    @abstractmethod
    async def transcribe_stream(self, audio_chunk: bytes) -> Optional[str]:
        """Stream transcription for real-time processing"""
        pass
    
    @abstractmethod
    async def is_available(self) -> bool:
        """Check if service is available"""
        pass


class DeepgramSTT(STTProvider):
    """Deepgram cloud STT with streaming support"""
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.client: Optional[DeepgramClient] = None
        self._stream_buffer = bytearray()
        self._initialized = False
    
    async def _ensure_client(self):
        if not self._initialized and self.api_key:
            try:
                config = DeepgramClientOptions(verbose=False)
                self.client = DeepgramClient(self.api_key, config=config)
                self._initialized = True
            except Exception as e:
                print(f"Failed to initialize Deepgram client: {e}")
    
    async def transcribe(self, audio_data: bytes, sample_rate: int = 16000) -> str:
        """Transcribe complete audio file"""
        await self._ensure_client()
        
        if not self.client:
            raise RuntimeError("Deepgram client not initialized")
        
        try:
            # Use async-friendly approach with aiohttp
            async with aiohttp.ClientSession() as session:
                headers = {
                    "Authorization": f"Token {self.api_key}",
                    "Content-Type": "audio/webm"
                }
                
                async with session.post(
                    "https://api.deepgram.com/v1/listen",
                    headers=headers,
                    data=audio_data,
                    params={
                        "model": "nova-2",
                        "smart_format": "true",
                        "punctuate": "true",
                        "language": "en-US"
                    }
                ) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        raise RuntimeError(f"Deepgram API error: {error_text}")
                    
                    result = await response.json()
                    transcript = result.get("results", {}).get("channels", [{}])[0].get("alternatives", [{}])[0].get("transcript", "")
                    return transcript.strip()
                    
        except Exception as e:
            print(f"Deepgram transcription failed: {e}")
            raise
    
    async def transcribe_stream(self, audio_chunk: bytes) -> Optional[str]:
        """Stream transcription - accumulate chunks and transcribe periodically"""
        self._stream_buffer.extend(audio_chunk)
        
        # Transcribe every 5 seconds of audio (approx 80KB at 16kHz)
        if len(self._stream_buffer) >= 80000:
            try:
                audio_bytes = bytes(self._stream_buffer)
                self._stream_buffer.clear()
                return await self.transcribe(audio_bytes)
            except Exception as e:
                print(f"Stream transcription error: {e}")
                return None
        
        return None
    
    async def is_available(self) -> bool:
        """Check Deepgram API availability"""
        await self._ensure_client()
        return self._initialized and self.client is not None


class WhisperSTT(STTProvider):
    """Local Whisper.cpp STT for privacy-first transcription"""
    
    def __init__(self, model_path: Optional[str] = None):
        self.model_path = model_path or "./models/ggml-base.en.bin"
        self.model = None
        self._initialized = False
    
    async def _ensure_model(self):
        if not self._initialized:
            try:
                # Lazy import to avoid heavy dependency if not used
                import whisper
                self.model = whisper.load_model("base")
                self._initialized = True
            except ImportError:
                print("Whisper not installed. Install with: pip install openai-whisper")
            except Exception as e:
                print(f"Failed to load Whisper model: {e}")
    
    async def transcribe(self, audio_data: bytes, sample_rate: int = 16000) -> str:
        """Transcribe using local Whisper model"""
        await self._ensure_model()
        
        if not self.model:
            raise RuntimeError("Whisper model not loaded")
        
        try:
            # Convert bytes to numpy array (async-safe with thread pool)
            import numpy as np
            from scipy.io import wavio
            
            # Decode audio
            audio_array = np.frombuffer(audio_data, dtype=np.float32)
            
            # Run inference in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                lambda: self.model.transcribe(audio_array, language="en")
            )
            
            return result["text"].strip()
            
        except Exception as e:
            print(f"Whisper transcription failed: {e}")
            raise
    
    async def transcribe_stream(self, audio_chunk: bytes) -> Optional[str]:
        """Stream transcription with local Whisper"""
        # For local Whisper, batch processing is more efficient
        return await self.transcribe(audio_chunk)
    
    async def is_available(self) -> bool:
        """Check if Whisper is available"""
        await self._ensure_model()
        return self._initialized and self.model is not None


class STTService:
    """Unified STT service with automatic fallback"""
    
    def __init__(self, deepgram_api_key: Optional[str] = None, use_local_first: bool = False):
        self.use_local_first = use_local_first
        self.deepgram = DeepgramSTT(deepgram_api_key) if deepgram_api_key else None
        self.whisper = WhisperSTT()
        
        # Track primary provider
        self._primary: Optional[STTProvider] = None
    
    async def initialize(self):
        """Initialize and select best available provider"""
        if self.use_local_first:
            if await self.whisper.is_available():
                self._primary = self.whisper
                print("Using local Whisper for STT")
                return
        
        # Try Deepgram
        if self.deepgram and await self.deepgram.is_available():
            self._primary = self.deepgram
            print("Using Deepgram for STT")
            return
        
        # Fallback to Whisper
        if await self.whisper.is_available():
            self._primary = self.whisper
            print("Using local Whisper for STT (fallback)")
            return
        
        raise RuntimeError("No STT provider available")
    
    async def transcribe(self, audio_data: bytes, sample_rate: int = 16000) -> str:
        """Transcribe audio with automatic fallback"""
        if not self._primary:
            await self.initialize()
        
        try:
            return await self._primary.transcribe(audio_data, sample_rate)
        except Exception as e:
            print(f"Primary STT failed: {e}, trying fallback...")
            
            # Try alternative provider
            if self._primary == self.deepgram and await self.whisper.is_available():
                self._primary = self.whisper
                return await self.whisper.transcribe(audio_data, sample_rate)
            elif self._primary == self.whisper and self.deepgram and await self.deepgram.is_available():
                self._primary = self.deepgram
                return await self.deepgram.transcribe(audio_data, sample_rate)
            
            raise RuntimeError(f"All STT providers failed: {e}")
    
    async def transcribe_stream(self, audio_chunk: bytes) -> Optional[str]:
        """Stream transcription"""
        if not self._primary:
            await self.initialize()
        
        return await self._primary.transcribe_stream(audio_chunk)
    
    def get_provider_name(self) -> str:
        """Get current provider name"""
        if self._primary == self.deepgram:
            return "Deepgram"
        elif self._primary == self.whisper:
            return "Whisper"
        return "Unknown"
