"""
WebSocket Connection Manager
Handles multiple device connections and broadcasting
"""
import asyncio
from typing import Dict, Set, Optional
from fastapi import WebSocket


class ConnectionManager:
    """Manage WebSocket connections for multiple devices"""
    
    def __init__(self):
        # device_id -> WebSocket mapping
        self.active_connections: Dict[str, WebSocket] = {}
        # Track connection metadata
        self.connection_info: Dict[str, dict] = {}
        self._lock = asyncio.Lock()
    
    async def connect(self, websocket: WebSocket, device_id: str):
        """Register a new connection"""
        async with self._lock:
            self.active_connections[device_id] = websocket
            self.connection_info[device_id] = {
                "connected_at": asyncio.get_event_loop().time(),
                "message_count": 0
            }
    
    async def disconnect(self, device_id: str):
        """Remove a connection"""
        async with self._lock:
            if device_id in self.active_connections:
                del self.active_connections[device_id]
            if device_id in self.connection_info:
                del self.connection_info[device_id]
    
    async def send_to_device(self, device_id: str, message: dict) -> bool:
        """Send message to specific device"""
        if device_id not in self.active_connections:
            return False
        
        try:
            websocket = self.active_connections[device_id]
            await websocket.send_json(message)
            
            # Update stats
            if device_id in self.connection_info:
                self.connection_info[device_id]["message_count"] += 1
            
            return True
        except Exception as e:
            print(f"Failed to send to {device_id}: {e}")
            await self.disconnect(device_id)
            return False
    
    async def broadcast(self, message: dict):
        """Broadcast message to all connected devices"""
        async with self._lock:
            disconnected = []
            
            for device_id, websocket in self.active_connections.items():
                try:
                    await websocket.send_json(message)
                    if device_id in self.connection_info:
                        self.connection_info[device_id]["message_count"] += 1
                except Exception as e:
                    print(f"Broadcast failed for {device_id}: {e}")
                    disconnected.append(device_id)
            
            # Clean up failed connections
            for device_id in disconnected:
                await self.disconnect(device_id)
    
    async def broadcast_to_others(self, sender_device: str, message: dict):
        """Broadcast to all devices except sender"""
        async with self._lock:
            disconnected = []
            
            for device_id, websocket in self.active_connections.items():
                if device_id == sender_device:
                    continue
                
                try:
                    await websocket.send_json(message)
                    if device_id in self.connection_info:
                        self.connection_info[device_id]["message_count"] += 1
                except Exception as e:
                    print(f"Broadcast failed for {device_id}: {e}")
                    disconnected.append(device_id)
            
            # Clean up failed connections
            for device_id in disconnected:
                await self.disconnect(device_id)
    
    def get_active_devices(self) -> list[str]:
        """Get list of connected device IDs"""
        return list(self.active_connections.keys())
    
    def get_connection_count(self) -> int:
        """Get number of active connections"""
        return len(self.active_connections)
    
    async def get_stats(self) -> dict:
        """Get connection statistics"""
        async with self._lock:
            return {
                "total_connections": len(self.active_connections),
                "devices": self.get_active_devices(),
                "connection_info": self.connection_info.copy()
            }
