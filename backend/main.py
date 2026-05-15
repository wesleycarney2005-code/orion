"""
Orion Backend - FastAPI Entry Point
WebSocket + REST API for voice, vision, and sync
"""
import asyncio
import json
import logging
from contextlib import asynccontextmanager
from typing import Dict, Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os

from config.settings import settings, get_settings, OrionSettings
from services.voice.stt import STTService
from services.voice.tts import TTSService
from services.voice.pipeline import VoicePipeline, VoiceResult
from services.websocket.manager import ConnectionManager
from services.orion.engine import OrionEngine
from services.sync.manager import DeviceSyncManager

logging.basicConfig(
    level=settings.log_level,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("orion")


class AppState:
    def __init__(self):
        self.orion: Optional[OrionEngine] = None
        self.voice_pipeline: Optional[VoicePipeline] = None
        self.ws_manager: Optional[ConnectionManager] = None
        self.stt_service: Optional[STTService] = None
        self.tts_service: Optional[TTSService] = None
        self.sync_manager: Optional[DeviceSyncManager] = None


app_state = AppState()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Orion backend...")

    try:
        missing_keys = settings.validate_keys()
        if missing_keys:
            logger.warning(f"Missing API keys: {missing_keys}")

        app_state.stt_service = STTService(
            deepgram_api_key=settings.deepgram_api_key,
            use_local_first=settings.voice.process_locally
        )
        app_state.tts_service = TTSService(
            elevenlabs_api_key=settings.elevenlabs_api_key,
            default_voice_id=settings.voice.elevenlabs_voice_id,
            use_local_first=settings.voice.process_locally
        )
        app_state.voice_pipeline = VoicePipeline(
            stt_service=app_state.stt_service,
            tts_service=app_state.tts_service,
            llm_client=None,
            system_prompt=None
        )
        app_state.ws_manager = ConnectionManager()
        app_state.orion = OrionEngine(config=settings)

        if settings.sync.enabled and settings.sync.ably_key:
            app_state.sync_manager = DeviceSyncManager(
                ably_key=settings.sync.ably_key,
                redis_url=settings.sync.redis_url,
                encryption_enabled=settings.sync.encryption_enabled,
            )
            await app_state.sync_manager.initialize_redis()
            logger.info("Cross-device sync initialized")
        else:
            logger.info("Cross-device sync disabled")

        asyncio.create_task(app_state.orion.monitor_systems())
        logger.info(f"Orion backend started on {settings.host}:{settings.port}")

    except Exception as e:
        logger.error(f"Startup failed: {e}")
        raise

    yield

    logger.info("Shutting down Orion backend...")
    if app_state.orion:
        await app_state.orion.shutdown()
    if app_state.sync_manager:
        await app_state.sync_manager.shutdown()
    logger.info("Orion backend stopped")


app = FastAPI(
    title="Orion AI",
    description="Voice-first AI co-founder with webcam awareness and cross-device sync",
    version="0.1.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve the mobile frontend
frontend_dir = os.path.join(os.path.dirname(__file__), "..", "frontend")
if os.path.isdir(frontend_dir):
    app.mount("/static", StaticFiles(directory=frontend_dir), name="static")


@app.get("/")
async def serve_frontend():
    index_path = os.path.join(os.path.dirname(__file__), "..", "frontend", "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "Orion API running. Frontend not found."}


# ============================================================================
# WebSocket
# ============================================================================

@app.websocket("/ws/orion")
async def orion_websocket(websocket: WebSocket, device_id: str = "unknown", auth_token: Optional[str] = None):
    await websocket.accept()
    await app_state.ws_manager.connect(websocket, device_id)

    await websocket.send_json({
        "type": "connected",
        "device_id": device_id,
        "message": "Connected to Orion",
        "services": {
            "stt": app_state.stt_service.get_provider_name() if app_state.stt_service else "unavailable",
            "tts": app_state.tts_service.get_provider_name() if app_state.tts_service else "unavailable"
        }
    })

    try:
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type", "unknown")

            if msg_type == "voice_input":
                response = await handle_voice_input(data, device_id)
            elif msg_type == "text_input":
                response = await handle_text_input(data, device_id)
            elif msg_type == "webcam_frame":
                response = await handle_webcam_frame(data, device_id)
            elif msg_type == "file_query":
                response = await handle_file_query(data, device_id)
            elif msg_type == "sync_request":
                response = await handle_sync_request(data, device_id)
            else:
                response = {"type": "error", "message": f"Unknown message type: {msg_type}"}

            await websocket.send_json(response)

            if msg_type in ["voice_input", "text_input"]:
                await app_state.ws_manager.broadcast_to_others(
                    sender_device=device_id,
                    message={"type": "sync_update", "update": response}
                )

    except WebSocketDisconnect:
        logger.info(f"Device disconnected: {device_id}")
        await app_state.ws_manager.disconnect(device_id)
    except Exception as e:
        logger.error(f"WebSocket error for {device_id}: {e}")
        await app_state.ws_manager.disconnect(device_id)


# ============================================================================
# Message Handlers
# ============================================================================

async def handle_voice_input(data: dict, device_id: str) -> dict:
    audio_base64 = data.get("audio")
    context = data.get("context", {})

    if not audio_base64:
        return {"type": "error", "message": "No audio data provided"}
    if not app_state.voice_pipeline:
        return {"type": "error", "message": "Voice pipeline not initialized"}

    context["device"] = device_id
    result = await app_state.voice_pipeline.process(
        audio_base64=audio_base64,
        context=context,
        generate_audio_response=True
    )
    return {
        "type": "voice_response",
        "transcript": result.transcript,
        "response": result.response_text,
        "audioUrl": f"data:audio/wav;base64,{result.audio_base64}" if result.audio_base64 else None,
        "processingTime": result.processing_time_ms,
        "providers": {"stt": result.stt_provider, "tts": result.tts_provider},
        "confidence": result.confidence
    }


async def handle_text_input(data: dict, device_id: str) -> dict:
    text = data.get("text")
    context = data.get("context", {})

    if not text:
        return {"type": "error", "message": "No text provided"}
    if not app_state.orion:
        return {"type": "error", "message": "Orion engine not initialized"}

    response = await app_state.orion.reason(text, context)
    return {
        "type": "text_response",
        "query": text,
        "response": response.get("response", ""),
        "actions": response.get("actions_taken", [])
    }


async def handle_webcam_frame(data: dict, device_id: str) -> dict:
    frame_base64 = data.get("frame")
    context = data.get("context", {})

    if not frame_base64:
        return {"type": "error", "message": "No frame data provided"}
    if not app_state.orion:
        return {"type": "error", "message": "Orion engine not initialized"}

    analysis = await app_state.orion.analyze_frame(frame_base64, context)
    return {
        "type": "vision_analysis",
        "analysis": analysis.get("insights", []),
        "confidence": analysis.get("confidence", 0.0),
        "temporalContext": analysis.get("temporal_context", False)
    }


async def handle_file_query(data: dict, device_id: str) -> dict:
    query = data.get("query")
    file_paths = data.get("paths", [])

    if not query:
        return {"type": "error", "message": "No query provided"}
    if not app_state.orion:
        return {"type": "error", "message": "Orion engine not initialized"}

    results = await app_state.orion.query_files(query, file_paths)
    return {
        "type": "file_results",
        "query": query,
        "results": results.get("matches", []),
        "sources": results.get("sources", [])
    }


async def handle_sync_request(data: dict, device_id: str) -> dict:
    if not app_state.orion:
        return {"type": "error", "message": "Orion engine not initialized"}
    state = await app_state.orion.get_sync_state(device_id)
    return {"type": "sync_state", "state": state}


# ============================================================================
# REST Endpoints
# ============================================================================

@app.get("/api/health")
async def health_check():
    return {
        "status": "healthy",
        "version": "0.1.0",
        "services": {
            "orion_core": app_state.orion.is_ready() if app_state.orion else False,
            "voice_pipeline": app_state.voice_pipeline is not None,
            "websocket_manager": app_state.ws_manager is not None
        },
        "providers": {
            "stt": app_state.stt_service.get_provider_name() if app_state.stt_service else "unavailable",
            "tts": app_state.tts_service.get_provider_name() if app_state.tts_service else "unavailable"
        }
    }


@app.post("/api/files/index")
async def index_local_files(files: list[UploadFile] = File(...), device_id: str = "desktop"):
    if not app_state.orion:
        raise HTTPException(status_code=503, detail="Orion engine not ready")

    indexed = []
    for file in files:
        content = await file.read()
        result = await app_state.orion.index_file(filename=file.filename, content=content, device_id=device_id)
        indexed.append(result)

    return {"indexed": len(indexed), "files": [f.filename for f in files]}


@app.get("/api/config")
async def get_config():
    return {
        "environment": settings.environment,
        "features": {
            "voice_enabled": app_state.voice_pipeline is not None,
            "vision_enabled": settings.vision.enabled,
            "sync_enabled": True,
            "file_access_enabled": True
        },
        "limits": {
            "rate_limit_requests": settings.security.rate_limit_requests_per_minute,
            "voice_minutes_per_hour": settings.security.rate_limit_voice_minutes_per_hour
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.environment == "development",
        log_level=settings.log_level.lower()
    )
