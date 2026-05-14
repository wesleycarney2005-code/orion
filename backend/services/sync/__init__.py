# backend/services/sync/__init__.py
"""Cross-device synchronization module for Orion."""

from .manager import DeviceSyncManager

__all__ = ["DeviceSyncManager"]
