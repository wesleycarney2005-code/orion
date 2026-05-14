"""
Orion Backend Configuration Management
Pydantic settings for type-safe configuration loading
"""
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from typing import Optional, Literal
import os


class LLMSettings(BaseSettings):
    """LLM routing and fallback configuration"""
    primary_model: str = Field(default="anthropic/claude-3-5-sonnet-20241022")
    fallback_model: str = Field(default="openai/gpt-4o-mini")
    local_fallback: str = Field(default="ollama/mistral:7b-instruct")
    cost_threshold_usd: float = Field(default=0.02)
    latency_threshold_ms: int = Field(default=2000)
    max_response_tokens: int = Field(default=120)


class VoiceSettings(BaseSettings):
    """Voice service configuration"""
    # STT
    deepgram_api_key: Optional[str] = None
    stt_primary: Literal["deepgram", "whisper"] = "deepgram"
    
    # TTS
    elevenlabs_api_key: Optional[str] = None
    elevenlabs_voice_id: str = Field(default="Ultron-Voice")
    tts_primary: Literal["elevenlabs", "coqui"] = "elevenlabs"
    
    # Privacy
    process_locally: bool = Field(default=True)
    auto_delete_audio: bool = Field(default=True)


class VisionSettings(BaseSettings):
    """Vision engine configuration"""
    enabled: bool = Field(default=True)
    model: str = Field(default="llava-hf/llava-1.5-7b-hf")
    quantization: Literal["4bit", "8bit", "none"] = "4bit"
    frame_interval_sec: int = Field(default=2)
    process_locally: bool = Field(default=True)
    blur_faces: bool = Field(default=True)
    auto_delete_frames: bool = Field(default=True)


class MemorySettings(BaseSettings):
    """Memory system configuration"""
    chromadb_path: str = Field(default="./data/chroma")
    neo4j_uri: str = Field(default="bolt://localhost:7687")
    neo4j_user: str = Field(default="neo4j")
    neo4j_password: Optional[str] = None
    redis_url: str = Field(default="redis://localhost:6379")


class SyncSettings(BaseSettings):
    """Cross-device synchronization configuration"""
    enabled: bool = Field(default=False)
    provider: Literal["ably", "pusher", "self-hosted"] = "ably"
    ably_key: Optional[str] = None
    redis_url: str = Field(default="redis://localhost:6379")
    crdt: Literal["yjs"] = "yjs"
    encryption_enabled: bool = Field(default=True)
    offline_queue_max_size_mb: int = Field(default=50)
    sync_on_reconnect: bool = Field(default=True)


class SecuritySettings(BaseSettings):
    """Security and authentication configuration"""
    jwt_secret: str = Field(default="change-me-in-production")
    encryption_key: Optional[str] = None
    require_auth: bool = Field(default=True)
    rate_limit_requests_per_minute: int = Field(default=60)
    rate_limit_voice_minutes_per_hour: int = Field(default=30)
    audit_log: bool = Field(default=True)


class OrionSettings(BaseSettings):
    """Main Orion configuration"""
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    # Core
    environment: Literal["development", "staging", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8000)
    
    # Sub-settings
    llm: LLMSettings = Field(default_factory=LLMSettings)
    voice: VoiceSettings = Field(default_factory=VoiceSettings)
    vision: VisionSettings = Field(default_factory=VisionSettings)
    memory: MemorySettings = Field(default_factory=MemorySettings)
    sync: SyncSettings = Field(default_factory=SyncSettings)
    security: SecuritySettings = Field(default_factory=SecuritySettings)
    
    # API Keys (loaded from env)
    openai_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None
    deepgram_api_key: Optional[str] = None
    elevenlabs_api_key: Optional[str] = None
    
    def is_production(self) -> bool:
        return self.environment == "production"
    
    def validate_keys(self) -> list[str]:
        """Validate required API keys are present"""
        missing = []
        
        if self.voice.stt_primary == "deepgram" and not self.deepgram_api_key:
            missing.append("DEEPGRAM_API_KEY")
        
        if self.voice.tts_primary == "elevenlabs" and not self.elevenlabs_api_key:
            missing.append("ELEVENLABS_API_KEY")
        
        if not self.anthropic_api_key and not self.openai_api_key:
            missing.append("ANTHROPIC_API_KEY or OPENAI_API_KEY")
        
        return missing


# Global settings instance
settings = OrionSettings()


def get_settings() -> OrionSettings:
    """Get settings instance (for dependency injection)"""
    return settings
