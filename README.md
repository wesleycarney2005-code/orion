# 🦅 Orion - Voice-First AI Co-Founder

**Voice-first • Webcam-aware • Cross-device • Local-first • Open Source**

Orion is a next-generation AI assistant that goes beyond chatbots to become your proactive co-founder. With voice commands, real-time webcam context awareness, and seamless cross-device synchronization, Orion monitors your business metrics, code health, and customer signals while you focus on building.

## ✨ Key Features

- 🎤 **Voice-First Interface**: Natural voice commands with Deepgram STT + ElevenLabs TTS
- 👁️ **Webcam Vision**: Real-time screen/context analysis with LLaVA vision models
- 📱 **Cross-Device Sync**: Start on desktop, continue on mobile with Ably + Yjs CRDTs
- 🔐 **Privacy-First**: Local processing by default, E2E encryption for sync
- 🧠 **Adaptive Intelligence**: Learns your preferences and working style
- ⚡ **Proactive Monitoring**: Alerts you to revenue drops, bugs, and opportunities

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────┐
│                    ORION CORE                        │
├─────────────────────────────────────────────────────┤
│  🧠 Multi-LLM Orchestrator (LiteLLM + LangGraph)    │
│  👁️ Vision Engine (LLaVA + OpenCV)                  │
│  📁 Local File Intelligence (RAG + ChromaDB)        │
│  📱 Cross-Device Sync (Ably + Redis + Yjs)          │
│  🤖 Agent Orchestrator (Flux/Relay/Scout/Vision)    │
│  🔌 Integration Hub (Stripe/GitHub/Slack/etc)       │
└─────────────────────────────────────────────────────┘
```

## 📦 Project Structure

```
orion/
├── backend/                 # Python FastAPI backend
│   ├── main.py             # Entry point
│   ├── config/             # Settings management
│   ├── services/
│   │   ├── voice/          # STT/TTS pipeline
│   │   ├── websocket/      # Connection management
│   │   ├── orion/          # Core reasoning engine
│   │   └── sync/           # Cross-device sync (NEW!)
│   ├── tests/              # Test suite
│   └── requirements.txt    # Python dependencies
├── frontend/               # Tauri + React frontend (coming soon)
├── config/                 # Configuration templates
└── docs/                   # Documentation
```

## 🚀 Quick Start

### Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/macOS
# or: .\venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt

# Copy environment template
cp .env.example .env

# Edit .env with your API keys
# Required: ANTHROPIC_API_KEY or OPENAI_API_KEY
# Optional: DEEPGRAM_API_KEY, ELEVENLABS_API_KEY, ABLY_API_KEY

# Start Redis (required for sync)
docker run -d -p 6379:6379 --name orion-redis redis:latest

# Run the server
uvicorn main:app --reload
```

Access the API docs at http://localhost:8000/docs

### Enable Cross-Device Sync (Optional)

1. Get an Ably API key from https://ably.com
2. Update `.env`:
   ```env
   SYNC_ENABLED=true
   ABLY_API_KEY=your_ably_key_here
   ```
3. Install sync dependencies:
   ```bash
   pip install ably redis
   ```

See [SYNC_IMPLEMENTATION.md](backend/SYNC_IMPLEMENTATION.md) for detailed setup.

## 🔐 Privacy & Security

- **Local Processing**: Audio/video processed on-device by default
- **E2E Encryption**: Sync payloads encrypted with libsodium (optional)
- **No Data Retention**: Audio frames auto-deleted after processing
- **Transparent Logging**: All decisions logged for auditability
- **Human-in-the-Loop**: Explicit approval required for destructive actions

## 🛠️ Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Runtime** | Python 3.12 + asyncio | High-performance async I/O |
| **API** | FastAPI | REST + WebSocket server |
| **LLM** | LiteLLM + LangGraph | Multi-model routing |
| **STT** | Deepgram + Whisper.cpp | Speech-to-text |
| **TTS** | ElevenLabs + Coqui | Text-to-speech |
| **Vision** | LLaVA + OpenCV | Webcam analysis |
| **Sync** | Ably + Redis + Yjs | Cross-device state |
| **Memory** | ChromaDB + Neo4j | Vector + graph storage |
| **Frontend** | Tauri + React | Desktop/mobile apps |

## 📊 Development Status

| Component | Status | Progress |
|-----------|--------|----------|
| Backend Core | ✅ Complete | 100% |
| Voice Pipeline | ✅ Complete | 100% |
| WebSocket Manager | ✅ Complete | 100% |
| Cross-Device Sync | ✅ Complete | 100% |
| Vision Engine | 🚧 In Progress | 70% |
| Memory Systems | 🚧 In Progress | 60% |
| Frontend UI | ⏳ Planned | 0% |
| Mobile Apps | ⏳ Planned | 0% |

## 🧪 Testing

```bash
cd backend

# Run all tests
pytest

# Run specific test file
pytest tests/test_voice_pipeline.py -v

# Run with coverage
pytest --cov=services --cov-report=html
```

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📚 Documentation

- [Quick Start Guide](backend/QUICKSTART.md)
- [Sync Implementation](backend/SYNC_IMPLEMENTATION.md)
- [API Documentation](http://localhost:8000/docs)
- [Development Notes](DEVELOPMENT.md)

## 🎯 Roadmap

- [ ] Vision engine with webcam streaming
- [ ] Frontend Tauri application
- [ ] Mobile apps (iOS/Android)
- [ ] Sub-agent system (Flux/Relay/Scout)
- [ ] Stripe/GitHub integrations
- [ ] Local LLM fallback (Ollama/vLLM)
- [ ] Advanced RAG with file indexing

## 📄 License

MIT License - see LICENSE file for details

---

**Built with ❤️ using Qwen Coder**

*Status: Active development - Early prototype*
