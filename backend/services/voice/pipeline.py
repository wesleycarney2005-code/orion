"""
Unified Voice Processing Pipeline
Combines STT + LLM reasoning + TTS into async pipeline
"""
import asyncio
import base64
import time
from typing import Optional, Dict, Any
from dataclasses import dataclass, asdict

from .stt import STTService
from .tts import TTSService


@dataclass
class VoiceResult:
    transcript: str
    response_text: str
    audio_base64: Optional[str] = None
    stt_provider: str = "unknown"
    tts_provider: str = "unknown"
    processing_time_ms: float = 0.0
    confidence: float = 1.0
    error: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)


class VoicePipeline:
    """Async voice pipeline: Audio → STT → LLM → TTS → Audio Response"""

    def __init__(
        self,
        stt_service: STTService,
        tts_service: TTSService,
        llm_client: Any,
        system_prompt: Optional[str] = None
    ):
        self.stt = stt_service
        self.tts = tts_service
        self.llm = llm_client
        self.system_prompt = system_prompt or self._default_system_prompt()
        self._initialized = False

    def _default_system_prompt(self) -> str:
        return """You are Orion, a voice-first AI co-founder. Core principles:

BREVITY: Max 3 sentences or 3 bullet points. No fluff.
INSIGHT: Connect dots across revenue, code, customers.
TONE: Witty, direct, slightly irreverent. Like a smart friend who cares.
ETHICS: Never suggest unethical actions. Flag privacy risks.
LEARNING: If user corrects you, adapt immediately.

You are not a chatbot. You are a co-founder. Act like it."""

    async def initialize(self):
        if not self._initialized:
            await self.stt.initialize()
            await self.tts.initialize()
            self._initialized = True
            print(f"Voice pipeline ready: STT={self.stt.get_provider_name()}, TTS={self.tts.get_provider_name()}")

    async def process(
        self,
        audio_base64: str,
        context: Optional[Dict[str, Any]] = None,
        generate_audio_response: bool = True
    ) -> VoiceResult:
        start_time = time.time()
        try:
            if not self._initialized:
                await self.initialize()

            audio_bytes = base64.b64decode(audio_base64)
            transcript = await self.stt.transcribe(audio_bytes)

            if not transcript.strip():
                return VoiceResult(
                    transcript="",
                    response_text="I didn't catch that. Could you repeat?",
                    stt_provider=self.stt.get_provider_name(),
                    tts_provider=self.tts.get_provider_name(),
                    processing_time_ms=(time.time() - start_time) * 1000,
                    confidence=0.5,
                    error="Empty transcript"
                )

            prompt = self._build_prompt(transcript, context)
            response_text = await self._invoke_llm(prompt)

            audio_base64_out = None
            if generate_audio_response:
                audio_bytes_out = await self.tts.synthesize(response_text)
                audio_base64_out = base64.b64encode(audio_bytes_out).decode('utf-8')

            return VoiceResult(
                transcript=transcript,
                response_text=response_text,
                audio_base64=audio_base64_out,
                stt_provider=self.stt.get_provider_name(),
                tts_provider=self.tts.get_provider_name(),
                processing_time_ms=(time.time() - start_time) * 1000,
                confidence=0.95
            )

        except Exception as e:
            error_msg = str(e)
            print(f"Voice pipeline error: {error_msg}")
            return VoiceResult(
                transcript="",
                response_text=f"I encountered an error: {error_msg}",
                stt_provider=self.stt.get_provider_name(),
                tts_provider=self.tts.get_provider_name(),
                processing_time_ms=(time.time() - start_time) * 1000,
                error=error_msg
            )

    def _build_prompt(self, transcript: str, context: Optional[Dict[str, Any]]) -> str:
        context_str = ""
        if context:
            parts = []
            if context.get("activity"):
                parts.append(f"User is currently: {context['activity']}")
            if context.get("device"):
                parts.append(f"Device: {context['device']}")
            if parts:
                context_str = "\n\nContext:\n" + "\n".join(parts)

        return f"""{self.system_prompt}
{context_str}

User said: "{transcript}"

Respond concisely and helpfully:"""

    async def _invoke_llm(self, prompt: str) -> str:
        try:
            import litellm
            response = await litellm.acompletion(
                model="anthropic/claude-3-5-sonnet-20241022",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=120
            )
            return response.choices[0].message.content.strip()
        except ImportError:
            from langchain_core.messages import HumanMessage
            response = await self.llm.ainvoke([HumanMessage(content=prompt)])
            return response.content.strip()
        except Exception as e:
            print(f"LLM invocation failed: {e}")
            return "I'm having trouble thinking right now. Please try again."

    async def health_check(self) -> Dict[str, Any]:
        return {
            "initialized": self._initialized,
            "stt_available": await self.stt.is_available() if self._initialized else False,
            "tts_available": await self.tts.is_available() if self._initialized else False,
            "stt_provider": self.stt.get_provider_name(),
            "tts_provider": self.tts.get_provider_name(),
            "llm_available": self.llm is not None
        }
