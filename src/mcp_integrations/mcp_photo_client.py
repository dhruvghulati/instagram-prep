"""
MCP Photo Client - Integration layer for photo-related MCP servers.

This module provides a unified interface to access photos from:
1. Smart Photo Journal MCP (iCloud/macOS Photos)
2. Google Services MCP (Google Photos)

For local usage, it can directly use osxphotos library.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from pathlib import Path
from collections import Counter

# osxphotos is optional - only works on macOS with Python 3.10+
OSXPHOTOS_AVAILABLE = False
osxphotos = None
QueryOptions = None

try:
    import osxphotos as _osxphotos
    from osxphotos import QueryOptions as _QueryOptions
    osxphotos = _osxphotos
    QueryOptions = _QueryOptions
    OSXPHOTOS_AVAILABLE = True
except (ImportError, TypeError, SyntaxError):
    # osxphotos requires Python 3.10+ for type union syntax
    pass
except Exception as e:
    logger.warning(f"Could not import osxphotos: {e}")

from thefuzz import fuzz

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class Photo:
    """Represents a photo with metadata."""
    id: str
    filename: str
    path: str
    date: datetime
    location: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    persons: List[str] = field(default_factory=list)
    labels: List[str] = field(default_factory=list)
    keywords: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "filename": self.filename,
            "path": self.path,
            "date": self.date.isoformat(),
            "location": self.location,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "persons": self.persons,
            "labels": self.labels,
            "keywords": self.keywords,
        }


@dataclass
class PhotoAnalysis:
    """Analysis results from photo library."""
    total_photos: int
    top_locations: List[tuple]  # (location, count)
    top_people: List[tuple]  # (person, count)
    monthly_distribution: Dict[str, int]  # month -> count
    hourly_distribution: Dict[int, int]  # hour -> count
    common_labels: List[tuple]  # (label, count)


class SmartPhotoJournalClient:
    """
    Client for Smart Photo Journal MCP / direct osxphotos access.
    
    Uses osxphotos library directly when available for best performance.
    """
    
    def __init__(self):
        self._db: Optional[osxphotos.PhotosDB] = None
        self._loaded = False
        
        if not OSXPHOTOS_AVAILABLE:
            logger.warning("osxphotos not available. Install with: pip install osxphotos")
    
    def _ensure_db(self):
        """Ensure PhotosDB is loaded."""
        if not OSXPHOTOS_AVAILABLE:
            raise RuntimeError("osxphotos library not available")
        
        if self._db is None:
            logger.info("Loading macOS Photos library...")
            self._db = osxphotos.PhotosDB()
            self._loaded = True
            logger.info("Photos library loaded successfully")
        
        return self._db
    
    def _photo_to_dataclass(self, photo: Any) -> Photo:
        """Convert osxphotos.PhotoInfo to Photo dataclass."""
        # Extract filename using multiple fallback methods
        filename = (
            getattr(photo, "original_filename", None)
            or getattr(photo, "title", None)
            or (photo.path.split("/")[-1] if photo.path else None)
            or photo.filename
        )
        
        # Extract location info
        location_name = photo.place.name if photo.place else None
        lat = photo.latitude if hasattr(photo, 'latitude') else None
        lon = photo.longitude if hasattr(photo, 'longitude') else None
        
        return Photo(
            id=photo.uuid,
            filename=filename,
            path=photo.path or "",
            date=photo.date,
            location=location_name,
            latitude=lat,
            longitude=lon,
            persons=list(photo.persons) if photo.persons else [],
            labels=list(getattr(photo, "labels", [])),
            keywords=list(getattr(photo, "keywords", [])),
        )
    
    def _fuzzy_match(self, text: str, search_term: str, threshold: int = 60) -> bool:
        """Use fuzzy matching for flexible text searching."""
        if not text or not search_term:
            return False
        return fuzz.ratio(text.lower(), search_term.lower()) > threshold
    
    def get_all_photos(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> List[Photo]:
        """Get all photos, optionally filtered by date range."""
        db = self._ensure_db()
        
        query_params = {
            "photos": True,
            "movies": False,
            "incloud": True,
        }
        
        if start_date:
            query_params["from_date"] = start_date
        if end_date:
            query_params["to_date"] = end_date
        
        photos = db.query(QueryOptions(**query_params))
        
        return [self._photo_to_dataclass(p) for p in photos]
    
    def get_photos_last_year(self) -> List[Photo]:
        """Get all photos from the last 365 days."""
        end_date = datetime.now()
        start_date = end_date - timedelta(days=365)
        
        return self.get_all_photos(start_date=start_date, end_date=end_date)
    
    def location_search(self, location: str) -> List[Photo]:
        """
        Search photos by location name.
        
        Args:
            location: Location name to search for (fuzzy matching)
            
        Returns:
            List of matching photos
        """
        db = self._ensure_db()
        all_photos = db.photos()
        
        matching = [
            self._photo_to_dataclass(p)
            for p in all_photos
            if p.place and self._fuzzy_match(p.place.name, location)
        ]
        
        # Sort by date
        matching.sort(key=lambda x: x.date)
        
        logger.info(f"Found {len(matching)} photos from '{location}'")
        return matching
    
    def label_search(self, label: str) -> List[Photo]:
        """
        Search photos by label/keyword.
        
        Args:
            label: Label or keyword to search for
            
        Returns:
            List of matching photos
        """
        db = self._ensure_db()
        
        query_params = {
            "photos": True,
            "movies": False,
            "incloud": True,
            "ignore_case": True,
            "label": [label],
        }
        
        photos = db.query(QueryOptions(**query_params))
        result = [self._photo_to_dataclass(p) for p in photos]
        result.sort(key=lambda x: x.date)
        
        logger.info(f"Found {len(result)} photos with label '{label}'")
        return result
    
    def people_search(self, person: str) -> List[Photo]:
        """
        Search photos containing specific person.
        
        Args:
            person: Person name to search for (fuzzy matching)
            
        Returns:
            List of matching photos
        """
        db = self._ensure_db()
        all_photos = db.photos()
        
        matching = [
            self._photo_to_dataclass(p)
            for p in all_photos
            if p.persons and any(
                self._fuzzy_match(name, person) for name in p.persons
            )
        ]
        
        matching.sort(key=lambda x: x.date)
        
        logger.info(f"Found {len(matching)} photos with '{person}'")
        return matching
    
    def photo_analysis(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> PhotoAnalysis:
        """
        Analyze photo library patterns.
        
        Returns:
            PhotoAnalysis with statistics and patterns
        """
        db = self._ensure_db()
        
        query_params = {"photos": True, "movies": False, "incloud": True}
        if start_date:
            query_params["from_date"] = start_date
        if end_date:
            query_params["to_date"] = end_date
        
        photos = db.query(QueryOptions(**query_params))
        
        # Compute statistics
        location_counter = Counter()
        people_counter = Counter()
        label_counter = Counter()
        monthly_counter = Counter()
        hourly_counter = Counter()
        
        for photo in photos:
            # Location
            if photo.place and photo.place.name:
                location_counter[photo.place.name] += 1
            
            # People
            if photo.persons:
                for person in photo.persons:
                    people_counter[person] += 1
            
            # Labels
            if hasattr(photo, "labels") and photo.labels:
                for label in photo.labels:
                    label_counter[label] += 1
            
            # Monthly distribution
            month_key = photo.date.strftime("%Y-%m")
            monthly_counter[month_key] += 1
            
            # Hourly distribution
            hourly_counter[photo.date.hour] += 1
        
        return PhotoAnalysis(
            total_photos=len(photos),
            top_locations=location_counter.most_common(20),
            top_people=people_counter.most_common(20),
            monthly_distribution=dict(monthly_counter),
            hourly_distribution=dict(hourly_counter),
            common_labels=label_counter.most_common(20),
        )


class GoogleServicesMCPClient:
    """
    Client for Google Services MCP (Google Photos).
    
    Note: This requires the Google Services MCP server to be running
    and proper OAuth credentials configured.
    """
    
    def __init__(self, credentials_path: Optional[str] = None):
        self.credentials_path = credentials_path
        self._service = None
        logger.info("GoogleServicesMCPClient initialized (API access requires credentials)")
    
    def photos_list(self, date_range: Optional[tuple] = None) -> List[Photo]:
        """
        List photos from Google Photos.
        
        Note: This is a placeholder. Full implementation requires
        Google Photos API setup and OAuth credentials.
        """
        logger.warning(
            "Google Photos API integration requires OAuth setup. "
            "Use Smart Photo Journal MCP for iCloud Photos instead."
        )
        return []


class MCPPhotoClient:
    """
    Unified client for interacting with photo-related MCP servers.
    
    Provides a single interface to access photos from multiple sources:
    - iCloud/macOS Photos via Smart Photo Journal
    - Google Photos via Google Services MCP
    """
    
    def __init__(self):
        self.smart_photo_journal = SmartPhotoJournalClient()
        self.google_services = GoogleServicesMCPClient()
    
    def search_by_location(self, location: str) -> List[Photo]:
        """Find photos by location using Smart Photo Journal MCP."""
        return self.smart_photo_journal.location_search(location)
    
    def search_by_label(self, label: str) -> List[Photo]:
        """Find photos by label/event using Smart Photo Journal MCP."""
        return self.smart_photo_journal.label_search(label)
    
    def search_by_person(self, person: str) -> List[Photo]:
        """Find photos with specific person using Smart Photo Journal MCP."""
        return self.smart_photo_journal.people_search(person)
    
    def analyze_photo_patterns(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> PhotoAnalysis:
        """Get photo-taking patterns and insights."""
        return self.smart_photo_journal.photo_analysis(start_date, end_date)
    
    def get_photos_last_year(self) -> List[Photo]:
        """Get all photos from the last year."""
        return self.smart_photo_journal.get_photos_last_year()
    
    def get_google_photos(self, date_range: Optional[tuple] = None) -> List[Photo]:
        """Fetch photos from Google Photos (requires API setup)."""
        return self.google_services.photos_list(date_range)


# Export for convenience
__all__ = [
    "Photo",
    "PhotoAnalysis",
    "MCPPhotoClient",
    "SmartPhotoJournalClient",
    "GoogleServicesMCPClient",
]
