# Orion Backend - Quick Start Guide

## Overview

This backend provides the core voice processing pipeline for Orion AI:
- 🎤 **Speech-to-Text**: Deepgram (cloud) + Whisper (local fallback)
- 🔊 **Text-to-Speech**: ElevenLabs (premium) + Coqui (local fallback)  
- 💬 **WebSocket API**: Real-time bidirectional communication
- 🔄 **Cross-device sync**: State synchronization across devices

## Quick Start

### Option 1: Local Development (Recommended)

```bash
# 1. Create virtual environment
cd backend
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or: .\venv\Scripts\Activate  # Windows

# 2. Install dependencies
pip install -r requirements.txt

# 3. Copy environment file
cp .env.example .env
# Edit .env with your API keys (at minimum: ANTHROPIC_API_KEY or OPENAI_API_KEY)

# 4. Run the server
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Visit: http://localhost:8000/docs for interactive API documentation

### Option 2: Docker Compose

```bash
# 1. Copy environment file
cp .env.example .env
# Edit .env with your API keys

# 2. Start all services
docker-compose up -d

# 3. View logs
docker-compose logs -f orion-backend
```

Services will be available at:
- Backend: http://localhost:8000
- Redis: localhost:6379
- Neo4j: http://localhost:7474
- ChromaDB: http://localhost:8001

## Testing

```bash
# Run all tests
pytest

# Run specific test file
pytest tests/test_voice_pipeline.py -v

# Run with coverage
pytest --cov=services --cov-report=html
```

## API Usage

### WebSocket Connection

```javascript
// Connect to Orion
const ws = new WebSocket('ws://localhost:8000/ws/orion?device_id=desktop-1');

ws.onopen = () => {
  console.log('Connected to Orion');
};

ws.onmessage = (event) => {
  const msg = JSON.parse(event.data);
  console.log('Received:', msg);
};

// Send voice input
ws.send(JSON.stringify({
  type: 'voice_input',
  audio: base64AudioData,
  context: { activity: 'coding' }
}));
```

### REST Endpoints

```bash
# Health check
curl http://localhost:8000/api/health

# Get configuration
curl http://localhost:8000/api/config

# Index files
curl -X POST http://localhost:8000/api/files/index \
  -F "files=@document.pdf" \
  -F "device_id=desktop"
```

## Configuration

Key environment variables in `.env`:

| Variable | Description | Required |
|----------|-------------|----------|
| `ANTHROPIC_API_KEY` | Anthropic Claude API key | Yes* |
| `OPENAI_API_KEY` | OpenAI GPT API key | Yes* |
| `DEEPGRAM_API_KEY` | Deepgram STT API key | For cloud STT |
| `ELEVENLABS_API_KEY` | ElevenLabs TTS API key | For premium TTS |
| `REDIS_URL` | Redis connection URL | For sync |
| `NEO4J_PASSWORD` | Neo4j database password | For graph memory |

*At least one LLM API key is required

## Project Structure

```
backend/
├── main.py                 # FastAPI application entry point
├── config/
│   ├── settings.py         # Pydantic configuration management
│   └── __init__.py
├── services/
│   ├── voice/
│   │   ├── stt.py          # Speech-to-text (Deepgram + Whisper)
│   │   ├── tts.py          # Text-to-speech (ElevenLabs + Coqui)
│   │   ├── pipeline.py     # Unified voice processing pipeline
│   │   └── __init__.py
│   ├── websocket/
│   │   ├── manager.py      # WebSocket connection management
│   │   └── __init__.py
│   ├── orion/
│   │   ├── engine.py       # Core reasoning engine
│   │   └── __init__.py
│   └── __init__.py
├── utils/
│   └── __init__.py
├── tests/
│   ├── test_voice_pipeline.py
│   └── __init__.py
├── requirements.txt
├── docker-compose.yml
├── Dockerfile
└── .env.example
```

## Troubleshooting

### No STT Provider Available
- Ensure `DEEPGRAM_API_KEY` is set in `.env`
- Or install Whisper: `pip install openai-whisper`

### No TTS Provider Available  
- Ensure `ELEVENLABS_API_KEY` is set in `.env`
- Or install Coqui: `pip install coqui-tts`

### Import Errors
- Ensure you're in the `backend` directory
- Activate virtual environment
- Run: `pip install -r requirements.txt`

### Port Already in Use
- Change port in `.env`: `PORT=8001`
- Or kill existing process: `lsof -ti:8000 | xargs kill`

## Next Steps

1. **Test Voice Pipeline**: Use the WebSocket endpoint with audio data
2. **Configure Integrations**: Set up Stripe, GitHub, etc. in OrionEngine
3. **Build Frontend**: Connect Tauri/React frontend to WebSocket
4. **Enable Vision**: Implement webcam frame analysis in OrionEngine
5. **Set Up Memory**: Configure ChromaDB and Neo4j for long-term memory

## Support

- API Docs: http://localhost:8000/docs
- Issues: Create GitHub issue
- Logs: Check stdout or docker-compose logs
