"""
iCloud Photo Client - Cross-platform iCloud Photos access via web API.

This module provides iCloud Photos access that works on any platform,
making it suitable for:
- Remote/cloud-based photo processing
- Cross-platform applications
- Future conversion to iOS/mobile apps

Unlike osxphotos (which requires macOS), this uses the iCloud web API
via pyicloud to access photos from anywhere.
"""

import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Iterator
from pathlib import Path
from collections import Counter

PYICLOUD_AVAILABLE = False
PyiCloudService = None
PyiCloudAPIResponseException = None

try:
    from pyicloud import PyiCloudService
    from pyicloud.exceptions import PyiCloudAPIResponseException
    PYICLOUD_AVAILABLE = True
except (ImportError, Exception) as e:
    # May fail due to cryptography/cffi issues on some systems
    logging.getLogger(__name__).warning(f"pyicloud not available: {e}")

from .mcp_photo_client import Photo, PhotoAnalysis

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class ICloudCredentials:
    """Credentials for iCloud authentication."""
    apple_id: str
    password: str
    trust_session: bool = True


@dataclass
class ICloudPhoto:
    """Extended photo representation with iCloud-specific metadata."""
    id: str
    filename: str
    created: datetime
    dimensions: tuple
    size: int
    asset_type: str
    location: Optional[Dict[str, float]] = None

    # Reference to raw photo object for downloading
    _raw_photo: Any = field(default=None, repr=False)

    def to_photo(self) -> Photo:
        """Convert to standard Photo dataclass."""
        lat = None
        lon = None
        location_str = None

        if self.location:
            lat = self.location.get('latitude')
            lon = self.location.get('longitude')
            if lat and lon:
                location_str = f"{lat:.4f}, {lon:.4f}"

        return Photo(
            id=self.id,
            filename=self.filename,
            path="",  # iCloud photos don't have local paths
            date=self.created,
            location=location_str,
            latitude=lat,
            longitude=lon,
            persons=[],  # Not available via web API
            labels=[],   # Not available via web API
            keywords=[],
        )

    def download(self, destination: Path) -> Path:
        """Download photo to local filesystem."""
        if not self._raw_photo:
            raise ValueError("No raw photo reference available for download")

        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)

        # Get the original version
        download = self._raw_photo.download()

        with open(destination, 'wb') as f:
            f.write(download.content)

        return destination


class ICloudPhotoClient:
    """
    Cross-platform iCloud Photos client using web API.

    This client can access iCloud Photos from any platform, making it
    suitable for server-side processing and future mobile app development.

    Usage:
        client = ICloudPhotoClient()
        client.authenticate("apple_id@icloud.com", "password")

        # If 2FA required
        client.verify_2fa("123456")

        # Fetch photos
        photos = client.get_photos_from_year(2025)
    """

    def __init__(self):
        if not PYICLOUD_AVAILABLE:
            raise ImportError(
                "pyicloud not available. Install with: pip install pyicloud"
            )

        self._api: Optional[PyiCloudService] = None
        self._authenticated = False

    @property
    def is_authenticated(self) -> bool:
        """Check if client is authenticated."""
        return self._authenticated and self._api is not None

    @property
    def requires_2fa(self) -> bool:
        """Check if 2FA verification is needed."""
        if not self._api:
            return False
        return self._api.requires_2fa

    @property
    def requires_2sa(self) -> bool:
        """Check if 2-step verification is needed."""
        if not self._api:
            return False
        return self._api.requires_2sa

    def authenticate(
        self,
        apple_id: str,
        password: str,
        cookie_directory: Optional[str] = None
    ) -> bool:
        """
        Authenticate with iCloud.

        Args:
            apple_id: Apple ID email
            password: Password or app-specific password
            cookie_directory: Directory to store session cookies

        Returns:
            True if authentication successful (may still need 2FA)
        """
        try:
            kwargs = {}
            if cookie_directory:
                kwargs['cookie_directory'] = cookie_directory

            self._api = PyiCloudService(apple_id, password, **kwargs)
            self._authenticated = True

            if self.requires_2fa:
                logger.info("2FA verification required")
            elif self.requires_2sa:
                logger.info("2-step verification required")
            else:
                logger.info("Successfully authenticated with iCloud")

            return True

        except Exception as e:
            logger.error(f"Authentication failed: {e}")
            self._authenticated = False
            return False

    def verify_2fa(self, code: str) -> bool:
        """
        Verify 2FA code.

        Args:
            code: 6-digit verification code

        Returns:
            True if verification successful
        """
        if not self._api:
            raise RuntimeError("Must authenticate first")

        try:
            result = self._api.validate_2fa_code(code)
            if result:
                logger.info("2FA verification successful")

                # Trust this session to avoid future 2FA prompts
                if not self._api.is_trusted_session:
                    self._api.trust_session()
                    logger.info("Session trusted")

                return True
            else:
                logger.error("2FA verification failed")
                return False

        except Exception as e:
            logger.error(f"2FA verification error: {e}")
            return False

    def get_trusted_devices(self) -> List[Dict]:
        """Get list of trusted devices for 2-step verification."""
        if not self._api:
            raise RuntimeError("Must authenticate first")
        return self._api.trusted_devices

    def send_2sa_code(self, device: Dict) -> bool:
        """Send verification code to device (for 2-step auth)."""
        if not self._api:
            raise RuntimeError("Must authenticate first")
        return self._api.send_verification_code(device)

    def verify_2sa(self, device: Dict, code: str) -> bool:
        """Verify 2-step authentication code."""
        if not self._api:
            raise RuntimeError("Must authenticate first")
        return self._api.validate_verification_code(device, code)

    def _ensure_authenticated(self):
        """Ensure client is authenticated."""
        if not self.is_authenticated:
            raise RuntimeError("Not authenticated. Call authenticate() first.")
        if self.requires_2fa or self.requires_2sa:
            raise RuntimeError("2FA/2SA verification required before accessing photos")

    def _convert_photo(self, raw_photo: Any) -> ICloudPhoto:
        """Convert raw iCloud photo to ICloudPhoto."""
        location = None
        if hasattr(raw_photo, 'location') and raw_photo.location:
            location = raw_photo.location

        return ICloudPhoto(
            id=raw_photo.id,
            filename=raw_photo.filename,
            created=raw_photo.created,
            dimensions=raw_photo.dimensions or (0, 0),
            size=getattr(raw_photo, 'size', 0),
            asset_type=getattr(raw_photo, 'asset_type', 'photo'),
            location=location,
            _raw_photo=raw_photo,
        )

    def get_albums(self) -> List[str]:
        """Get list of album names."""
        self._ensure_authenticated()
        return list(self._api.photos.albums.keys())

    def get_album_photos(self, album_name: str) -> Iterator[ICloudPhoto]:
        """
        Get photos from a specific album.

        Args:
            album_name: Name of the album

        Yields:
            ICloudPhoto objects
        """
        self._ensure_authenticated()

        if album_name not in self._api.photos.albums:
            raise ValueError(f"Album not found: {album_name}")

        album = self._api.photos.albums[album_name]

        for photo in album:
            yield self._convert_photo(photo)

    def get_all_photos(
        self,
        limit: Optional[int] = None
    ) -> Iterator[ICloudPhoto]:
        """
        Get all photos from iCloud library.

        Args:
            limit: Maximum number of photos to return

        Yields:
            ICloudPhoto objects
        """
        self._ensure_authenticated()

        count = 0
        for photo in self._api.photos.all:
            yield self._convert_photo(photo)
            count += 1

            if limit and count >= limit:
                break

    def get_photos_from_year(
        self,
        year: int,
        limit: Optional[int] = None
    ) -> List[Photo]:
        """
        Get photos from a specific year.

        Args:
            year: Year to fetch photos from
            limit: Maximum number of photos

        Returns:
            List of Photo objects
        """
        self._ensure_authenticated()

        start_date = datetime(year, 1, 1)
        end_date = datetime(year, 12, 31, 23, 59, 59)

        photos = []
        count = 0

        logger.info(f"Fetching photos from {year}...")

        for photo in self._api.photos.all:
            if photo.created and start_date <= photo.created <= end_date:
                icloud_photo = self._convert_photo(photo)
                photos.append(icloud_photo.to_photo())
                count += 1

                if count % 100 == 0:
                    logger.info(f"Fetched {count} photos...")

                if limit and count >= limit:
                    break

        logger.info(f"Found {len(photos)} photos from {year}")
        return photos

    def get_photos_last_year(self, limit: Optional[int] = None) -> List[Photo]:
        """
        Get photos from the last 365 days.

        Args:
            limit: Maximum number of photos

        Returns:
            List of Photo objects
        """
        self._ensure_authenticated()

        end_date = datetime.now()
        start_date = end_date - timedelta(days=365)

        photos = []
        count = 0

        logger.info("Fetching photos from the last year...")

        for photo in self._api.photos.all:
            if photo.created and start_date <= photo.created <= end_date:
                icloud_photo = self._convert_photo(photo)
                photos.append(icloud_photo.to_photo())
                count += 1

                if count % 100 == 0:
                    logger.info(f"Fetched {count} photos...")

                if limit and count >= limit:
                    break

        logger.info(f"Found {len(photos)} photos from the last year")
        return photos

    def photo_analysis(
        self,
        year: Optional[int] = None,
        limit: int = 10000
    ) -> PhotoAnalysis:
        """
        Analyze photo library patterns.

        Args:
            year: Year to analyze (None for last 365 days)
            limit: Maximum photos to analyze

        Returns:
            PhotoAnalysis with statistics
        """
        if year:
            photos = self.get_photos_from_year(year, limit=limit)
        else:
            photos = self.get_photos_last_year(limit=limit)

        location_counter = Counter()
        monthly_counter = Counter()
        hourly_counter = Counter()

        for photo in photos:
            # Location
            if photo.location:
                location_counter[photo.location] += 1

            # Monthly distribution
            month_key = photo.date.strftime("%Y-%m")
            monthly_counter[month_key] += 1

            # Hourly distribution
            hourly_counter[photo.date.hour] += 1

        return PhotoAnalysis(
            total_photos=len(photos),
            top_locations=location_counter.most_common(20),
            top_people=[],  # Not available via web API
            monthly_distribution=dict(monthly_counter),
            hourly_distribution=dict(hourly_counter),
            common_labels=[],  # Not available via web API
        )

    def download_photo(
        self,
        photo: ICloudPhoto,
        destination: Path
    ) -> Path:
        """
        Download a photo to local filesystem.

        Args:
            photo: ICloudPhoto to download
            destination: Local path to save to

        Returns:
            Path to downloaded file
        """
        return photo.download(destination)


# Convenience function for quick testing
def quick_connect(apple_id: str, password: str) -> ICloudPhotoClient:
    """
    Quick connection helper for testing.

    Args:
        apple_id: Apple ID email
        password: Password

    Returns:
        Authenticated ICloudPhotoClient
    """
    client = ICloudPhotoClient()
    client.authenticate(apple_id, password)
    return client


__all__ = [
    "ICloudPhotoClient",
    "ICloudPhoto",
    "ICloudCredentials",
    "quick_connect",
    "PYICLOUD_AVAILABLE",
]
