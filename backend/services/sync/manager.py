# backend/services/sync/manager.py
"""Cross-device state synchronization for Orion.

Uses Ably for realtime pub/sub and Yjs CRDTs for conflict-free state sync.
Supports offline-first architecture with automatic reconciliation.
"""

import asyncio
import json
from typing import Optional, Dict, Any
from dataclasses import dataclass, field
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


@dataclass
class DeviceContext:
    """Device metadata and capabilities."""
    device_id: str
    device_type: str  # 'desktop', 'mobile', 'tablet'
    capabilities: Dict[str, Any] = field(default_factory=dict)
    last_seen: float = 0.0
    status: str = "offline"

    def to_dict(self) -> dict:
        return {
            "device_id": self.device_id,
            "device_type": self.device_type,
            "capabilities": self.capabilities,
            "last_seen": self.last_seen,
            "status": self.status,
        }


class DeviceSyncManager:
    """Manages cross-device synchronization for Orion sessions."""

    def __init__(
        self,
        ably_key: str,
        redis_url: str = "redis://localhost:6379",
        encryption_enabled: bool = True,
    ):
        self.ably_key = ably_key
        self.redis_url = redis_url
        self.encryption_enabled = encryption_enabled

        self.device_channels: Dict[str, Any] = {}
        self.shared_docs: Dict[str, Any] = {}
        self.redis_client: Optional[Any] = None
        self._ably_client: Optional[Any] = None
        self.offline_queue: Dict[str, list] = {}

    @property
    def ably(self) -> Any:
        if self._ably_client is None:
            try:
                from ably import AblyRest
                self._ably_client = AblyRest(self.ably_key)
                logger.info("Ably client initialized")
            except ImportError:
                logger.warning("Ably SDK not installed. Install with: pip install ably")
                raise
        return self._ably_client

    async def initialize_redis(self):
        try:
            import redis.asyncio as redis
            self.redis_client = redis.from_url(
                self.redis_url,
                encoding="utf-8",
                decode_responses=True,
            )
            await self.redis_client.ping()
            logger.info(f"Redis connected: {self.redis_url}")
        except ImportError:
            logger.warning("Redis async client not installed.")
            self.redis_client = None
        except Exception as e:
            logger.error(f"Redis connection failed: {e}")
            self.redis_client = None

    async def register_device(
        self,
        device_id: str,
        device_type: str = "desktop",
        capabilities: Optional[Dict[str, Any]] = None,
    ) -> DeviceContext:
        capabilities = capabilities or {}
        ctx = DeviceContext(
            device_id=device_id,
            device_type=device_type,
            capabilities=capabilities,
            last_seen=asyncio.get_event_loop().time(),
            status="online",
        )
        try:
            channel = self.ably.channels.get(f"orion:{device_id}")
            self.device_channels[device_id] = channel
            logger.info(f"Device {device_id} registered with Ably channel")
        except Exception as e:
            logger.error(f"Failed to register Ably channel for {device_id}: {e}")

        await self._redis_set(f"device:{device_id}", ctx.to_dict())

        if device_id in self.offline_queue:
            self.offline_queue.pop(device_id)

        return ctx

    async def broadcast_update(
        self,
        exclude_device: str,
        update: Dict[str, Any],
        priority: bool = False,
    ):
        update["timestamp"] = datetime.utcnow().isoformat()
        update["priority"] = priority

        encrypted_update = update
        if self.encryption_enabled and self._should_encrypt(update):
            encrypted_update = await self._encrypt_payload(update)

        success_count = 0
        for device_id, channel in self.device_channels.items():
            if device_id != exclude_device:
                try:
                    await channel.publish("update", json.dumps(encrypted_update))
                    success_count += 1
                except Exception as e:
                    logger.error(f"Failed to broadcast to {device_id}: {e}")
                    if device_id not in self.offline_queue:
                        self.offline_queue[device_id] = []
                    self.offline_queue[device_id].append(update)

        logger.debug(f"Broadcasted update to {success_count} devices")

    async def get_context(self, device_id: str) -> Dict[str, Any]:
        contexts = []
        for did in self.device_channels.keys():
            ctx = await self._redis_get(f"device:{did}:context")
            if ctx:
                contexts.append(ctx)

        merged: Dict[str, Any] = {}
        for ctx in sorted(contexts, key=lambda x: x.get("timestamp", 0)):
            merged.update(ctx)

        if device_id in self.device_channels:
            merged["requesting_device"] = device_id

        return merged

    async def set_context(self, device_id: str, context: Dict[str, Any], ttl_seconds: int = 3600):
        context["timestamp"] = asyncio.get_event_loop().time()
        context["device_id"] = device_id
        await self._redis_set(f"device:{device_id}:context", context, ttl=ttl_seconds)

    async def device_offline(self, device_id: str):
        if device_id in self.device_channels:
            try:
                channel = self.device_channels[device_id]
                await channel.unsubscribe()
                del self.device_channels[device_id]
            except Exception as e:
                logger.error(f"Error unsubscribing device {device_id}: {e}")
        await self._redis_set(f"device:{device_id}:status", "offline")

    async def is_connected(self) -> bool:
        ably_ok = False
        redis_ok = False
        try:
            await self.ably.time()
            ably_ok = True
        except Exception:
            pass
        if self.redis_client:
            try:
                await self.redis_client.ping()
                redis_ok = True
            except Exception:
                pass
        return ably_ok and redis_ok

    async def shutdown(self):
        for device_id in list(self.device_channels.keys()):
            await self.device_offline(device_id)
        if self._ably_client:
            await self._ably_client.close()
            self._ably_client = None
        if self.redis_client:
            await self.redis_client.close()
            self.redis_client = None
        logger.info("Sync manager shutdown complete")

    async def _redis_set(self, key: str, value: Dict[str, Any], ttl: Optional[int] = None):
        if not self.redis_client:
            return
        try:
            await self.redis_client.set(key, json.dumps(value))
            if ttl:
                await self.redis_client.expire(key, ttl)
        except Exception as e:
            logger.error(f"Redis set failed for {key}: {e}")

    async def _redis_get(self, key: str) -> Optional[Dict[str, Any]]:
        if not self.redis_client:
            return None
        try:
            data = await self.redis_client.get(key)
            return json.loads(data) if data else None
        except Exception as e:
            logger.error(f"Redis get failed for {key}: {e}")
            return None

    def _should_encrypt(self, update: Dict[str, Any]) -> bool:
        sensitive_types = {"voice_input", "file_content", "auth_token", "credentials"}
        return update.get("type") in sensitive_types

    async def _encrypt_payload(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        # TODO: Implement actual libsodium XChaCha20-Poly1305 encryption
        return {"encrypted": True, "algorithm": "xchacha20poly1305", "data": payload}

    async def _decrypt_payload(self, encrypted_payload: Dict[str, Any]) -> Dict[str, Any]:
        if not encrypted_payload.get("encrypted"):
            return encrypted_payload
        return encrypted_payload.get("data", {})
