"""
WebSocket Connection Manager
Handles multiple device connections and broadcasting
"""
import asyncio
from typing import Dict
from fastapi import WebSocket


class ConnectionManager:
    """Manage WebSocket connections for multiple devices"""

    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
        self.connection_info: Dict[str, dict] = {}
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket, device_id: str):
        async with self._lock:
            self.active_connections[device_id] = websocket
            self.connection_info[device_id] = {
                "connected_at": asyncio.get_event_loop().time(),
                "message_count": 0
            }

    async def disconnect(self, device_id: str):
        async with self._lock:
            self.active_connections.pop(device_id, None)
            self.connection_info.pop(device_id, None)

    async def send_to_device(self, device_id: str, message: dict) -> bool:
        if device_id not in self.active_connections:
            return False
        try:
            await self.active_connections[device_id].send_json(message)
            if device_id in self.connection_info:
                self.connection_info[device_id]["message_count"] += 1
            return True
        except Exception as e:
            print(f"Failed to send to {device_id}: {e}")
            await self.disconnect(device_id)
            return False

    async def broadcast(self, message: dict):
        async with self._lock:
            disconnected = []
            for device_id, websocket in self.active_connections.items():
                try:
                    await websocket.send_json(message)
                except Exception:
                    disconnected.append(device_id)
            for device_id in disconnected:
                await self.disconnect(device_id)

    async def broadcast_to_others(self, sender_device: str, message: dict):
        async with self._lock:
            disconnected = []
            for device_id, websocket in self.active_connections.items():
                if device_id == sender_device:
                    continue
                try:
                    await websocket.send_json(message)
                except Exception:
                    disconnected.append(device_id)
            for device_id in disconnected:
                await self.disconnect(device_id)

    def get_active_devices(self) -> list[str]:
        return list(self.active_connections.keys())

    def get_connection_count(self) -> int:
        return len(self.active_connections)

    async def get_stats(self) -> dict:
        async with self._lock:
            return {
                "total_connections": len(self.active_connections),
                "devices": self.get_active_devices(),
                "connection_info": self.connection_info.copy()
            }
