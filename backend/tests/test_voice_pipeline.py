"""
Voice Pipeline Tests
Test STT, TTS, and full voice processing pipeline
"""
import pytest
import base64
from unittest.mock import AsyncMock, MagicMock, patch

from services.voice.stt import STTService, DeepgramSTT, WhisperSTT
from services.voice.tts import TTSService, ElevenLabsTTS, CoquiTTS
from services.voice.pipeline import VoicePipeline, VoiceResult


class TestSTTService:
    """Test Speech-to-Text service"""
    
    @pytest.mark.asyncio
    async def test_deepgram_initialization(self):
        """Test Deepgram STT initialization"""
        stt = DeepgramSTT(api_key="test_key")
        assert stt.api_key == "test_key"
        assert not stt._initialized
        
        # Mock the client initialization
        with patch.object(stt, '_ensure_client', new_callable=AsyncMock):
            await stt._ensure_client()
            assert stt._initialized
    
    @pytest.mark.asyncio
    async def test_whisper_availability(self):
        """Test Whisper STT availability check"""
        stt = WhisperSTT()
        
        # Without whisper installed, should return False
        available = await stt.is_available()
        # Result depends on environment, just ensure it doesn't crash
        assert isinstance(available, bool)
    
    @pytest.mark.asyncio
    async def test_stt_service_fallback(self):
        """Test STT service fallback logic"""
        service = STTService(deepgram_api_key="test_key")
        
        # Mock both providers
        service.deepgram = AsyncMock()
        service.deepgram.is_available = AsyncMock(return_value=False)
        service.whisper = AsyncMock()
        service.whisper.is_available = AsyncMock(return_value=False)
        
        # Should raise when no provider available
        with pytest.raises(RuntimeError, match="No STT provider available"):
            await service.initialize()


class TestTTSService:
    """Test Text-to-Speech service"""
    
    @pytest.mark.asyncio
    async def test_elevenlabs_initialization(self):
        """Test ElevenLabs TTS initialization"""
        tts = ElevenLabsTTS(api_key="test_key", default_voice_id="test_voice")
        assert tts.api_key == "test_key"
        assert tts.default_voice_id == "test_voice"
        
        # Mock API call
        with patch('aiohttp.ClientSession') as mock_session:
            mock_response = MagicMock()
            mock_response.status = 200
            mock_response.json = AsyncMock(return_value={"voices": [{"voice_id": "test"}]})
            
            mock_session.return_value.__aenter__.return_value = mock_session.return_value
            mock_session.return_value.get.return_value.__aenter__.return_value = mock_response
            
            await tts._ensure_initialized()
            assert tts._initialized
    
    @pytest.mark.asyncio
    async def test_coqui_availability(self):
        """Test Coqui TTS availability check"""
        tts = CoquiTTS()
        
        # Without TTS installed, should return False
        available = await tts.is_available()
        assert isinstance(available, bool)


class TestVoicePipeline:
    """Test complete voice processing pipeline"""
    
    @pytest.fixture
    def mock_services(self):
        """Create mock STT and TTS services"""
        stt_mock = AsyncMock()
        stt_mock.initialize = AsyncMock()
        stt_mock.transcribe = AsyncMock(return_value="test transcript")
        stt_mock.get_provider_name = MagicMock(return_value="MockSTT")
        stt_mock.is_available = AsyncMock(return_value=True)
        
        tts_mock = AsyncMock()
        tts_mock.initialize = AsyncMock()
        tts_mock.synthesize = AsyncMock(return_value=b"fake audio data")
        tts_mock.get_provider_name = MagicMock(return_value="MockTTS")
        tts_mock.is_available = AsyncMock(return_value=True)
        
        return stt_mock, tts_mock
    
    @pytest.mark.asyncio
    async def test_pipeline_initialization(self, mock_services):
        """Test pipeline initialization"""
        stt, tts = mock_services
        
        pipeline = VoicePipeline(stt_service=stt, tts_service=tts, llm_client=None)
        await pipeline.initialize()
        
        assert pipeline._initialized
        stt.initialize.assert_called_once()
        tts.initialize.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_pipeline_process(self, mock_services):
        """Test complete voice processing"""
        stt, tts = mock_services
        
        pipeline = VoicePipeline(stt_service=stt, tts_service=tts, llm_client=None)
        pipeline._initialized = True  # Skip init for this test
        
        # Mock LLM
        with patch.object(pipeline, '_invoke_llm', new_callable=AsyncMock) as mock_llm:
            mock_llm.return_value = "test response"
            
            # Create fake audio (base64 encoded empty WAV)
            fake_audio = base64.b64encode(b"fake wav data").decode('utf-8')
            
            result = await pipeline.process(audio_base64=fake_audio)
            
            assert isinstance(result, VoiceResult)
            assert result.transcript == "test transcript"
            assert result.response_text == "test response"
            assert result.audio_base64 is not None
            assert result.error is None
    
    @pytest.mark.asyncio
    async def test_pipeline_empty_transcript(self, mock_services):
        """Test handling of empty transcript"""
        stt, tts = mock_services
        stt.transcribe = AsyncMock(return_value="")
        
        pipeline = VoicePipeline(stt_service=stt, tts_service=tts, llm_client=None)
        pipeline._initialized = True
        
        fake_audio = base64.b64encode(b"fake wav data").decode('utf-8')
        result = await pipeline.process(audio_base64=fake_audio)
        
        assert result.transcript == ""
        assert "didn't catch that" in result.response_text.lower()
    
    @pytest.mark.asyncio
    async def test_pipeline_error_handling(self, mock_services):
        """Test error handling in pipeline"""
        stt, tts = mock_services
        stt.transcribe = AsyncMock(side_effect=Exception("STT failed"))
        
        pipeline = VoicePipeline(stt_service=stt, tts_service=tts, llm_client=None)
        pipeline._initialized = True
        
        fake_audio = base64.b64encode(b"fake wav data").decode('utf-8')
        result = await pipeline.process(audio_base64=fake_audio)
        
        assert result.error is not None
        assert "STT failed" in result.error
    
    @pytest.mark.asyncio
    async def test_pipeline_context_inclusion(self, mock_services):
        """Test context inclusion in prompt"""
        stt, tts = mock_services
        
        pipeline = VoicePipeline(stt_service=stt, tts_service=tts, llm_client=None)
        pipeline._initialized = True
        
        with patch.object(pipeline, '_invoke_llm', new_callable=AsyncMock) as mock_llm:
            mock_llm.return_value = "contextual response"
            
            context = {"activity": "coding", "device": "desktop"}
            fake_audio = base64.b64encode(b"fake wav data").decode('utf-8')
            
            await pipeline.process(audio_base64=fake_audio, context=context)
            
            # Verify LLM was called (prompt building tested separately)
            mock_llm.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_health_check(self, mock_services):
        """Test pipeline health check"""
        stt, tts = mock_services
        
        pipeline = VoicePipeline(stt_service=stt, tts_service=tts, llm_client=None)
        pipeline._initialized = True
        
        health = await pipeline.health_check()
        
        assert isinstance(health, dict)
        assert "initialized" in health
        assert "stt_available" in health
        assert "tts_available" in health
        assert "stt_provider" in health
        assert "tts_provider" in health


class TestVoiceResult:
    """Test VoiceResult dataclass"""
    
    def test_result_creation(self):
        """Test VoiceResult creation"""
        result = VoiceResult(
            transcript="hello",
            response_text="hi there",
            audio_base64="base64data",
            stt_provider="Deepgram",
            tts_provider="ElevenLabs",
            processing_time_ms=150.5,
            confidence=0.95
        )
        
        assert result.transcript == "hello"
        assert result.response_text == "hi there"
        assert result.stt_provider == "Deepgram"
    
    def test_result_to_dict(self):
        """Test VoiceResult serialization"""
        result = VoiceResult(
            transcript="test",
            response_text="response"
        )
        
        result_dict = result.to_dict()
        
        assert isinstance(result_dict, dict)
        assert result_dict["transcript"] == "test"
        assert result_dict["response_text"] == "response"
        assert result_dict["error"] is None
