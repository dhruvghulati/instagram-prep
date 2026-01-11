"""MCP integration modules for photo services."""

from .mcp_photo_client import MCPPhotoClient, Photo, PhotoAnalysis
from .macos_photos_integration import MacOSPhotosIntegration

# Cross-platform iCloud client (optional)
ICloudPhotoClient = None
ICloudPhoto = None
PYICLOUD_AVAILABLE = False

try:
    from .icloud_photo_client import (
        ICloudPhotoClient,
        ICloudPhoto,
        PYICLOUD_AVAILABLE,
    )
except (ImportError, Exception):
    # May fail if pyicloud/cryptography not properly installed
    pass

__all__ = [
    "MCPPhotoClient",
    "MacOSPhotosIntegration",
    "Photo",
    "PhotoAnalysis",
    # Cross-platform
    "ICloudPhotoClient",
    "ICloudPhoto",
    "PYICLOUD_AVAILABLE",
]
