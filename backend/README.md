# Orion Backend - FastAPI Voice & WebSocket Pipeline

## Features
- 🎤 Dual STT: Deepgram (cloud) + Whisper.cpp (local fallback)
- 🔊 Dual TTS: ElevenLabs (premium) + Coqui (local fallback)
- 🔐 WebSocket with JWT authentication
- 🔄 Async voice processing pipeline
- 📊 Rate limiting and audit logging

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your API keys

# Run with uvicorn
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# Or use Docker
docker-compose up
```

## API Endpoints

### WebSocket
- `WS /ws/orion` - Primary voice/text/vision channel
  - Query params: `device_id`, `auth_token`

### REST
- `GET /api/health` - Health check
- `POST /api/files/index` - Index local files
- `POST /api/auth/login` - Authenticate device

## Configuration

See `config/orion.yaml` for runtime settings:
- LLM routing and fallbacks
- Voice service preferences
- Privacy defaults
- Integration credentials

## Testing

```bash
# Run tests
pytest tests/

# Test voice pipeline specifically
pytest tests/test_voice_pipeline.py -v
```
