"""
Event Detector - Identifies distinct events from photo metadata.

Uses time-gap clustering and location grouping to detect
when photos represent distinct events (e.g., trips, parties, gatherings).
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Tuple
from collections import defaultdict

# sklearn/numpy are optional - only used for advanced geo-clustering
SKLEARN_AVAILABLE = False
np = None
DBSCAN = None

def _try_import_sklearn():
    """Lazily try to import sklearn for geo-clustering."""
    global SKLEARN_AVAILABLE, np, DBSCAN
    if SKLEARN_AVAILABLE:
        return True
    try:
        import numpy as _np
        from sklearn.cluster import DBSCAN as _DBSCAN
        np = _np
        DBSCAN = _DBSCAN
        SKLEARN_AVAILABLE = True
        return True
    except (ImportError, ValueError):
        return False

from src.mcp_integrations.mcp_photo_client import Photo, PhotoAnalysis

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class Event:
    """Represents a detected event with associated photos."""
    id: str
    name: str
    start_date: datetime
    end_date: datetime
    location: Optional[str] = None
    photos: List[Photo] = field(default_factory=list)
    description: Optional[str] = None
    photo_count: int = 0
    
    def __post_init__(self):
        self.photo_count = len(self.photos)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "start_date": self.start_date.isoformat(),
            "end_date": self.end_date.isoformat(),
            "location": self.location,
            "description": self.description,
            "photo_count": self.photo_count,
            "photos": [p.to_dict() for p in self.photos],
        }


class EventDetector:
    """
    Detects distinct events from a collection of photos.
    
    Uses multiple strategies:
    1. Time-gap clustering: Photos taken >24h apart = different events
    2. Location clustering: Photos from different locations = different events
    3. Combination: Both time and location for better accuracy
    """
    
    def __init__(
        self,
        time_gap_hours: int = 24,
        min_photos_per_event: int = 3,
        location_distance_km: float = 50.0,
    ):
        """
        Initialize the event detector.
        
        Args:
            time_gap_hours: Hours between photos to consider a new event
            min_photos_per_event: Minimum photos to form an event
            location_distance_km: Distance in km to consider same location
        """
        self.time_gap_hours = time_gap_hours
        self.min_photos_per_event = min_photos_per_event
        self.location_distance_km = location_distance_km
    
    def detect_events(self, photos: List[Photo]) -> List[Event]:
        """
        Detect events from a list of photos.
        
        Args:
            photos: List of Photo objects with metadata
            
        Returns:
            List of detected Event objects
        """
        if not photos:
            logger.warning("No photos provided for event detection")
            return []
        
        # Sort photos by date
        sorted_photos = sorted(photos, key=lambda p: p.date)
        
        # Primary strategy: Time-gap clustering
        time_clusters = self._cluster_by_time_gap(sorted_photos)
        
        # Enhance with location information
        events = []
        for i, cluster in enumerate(time_clusters):
            event = self._create_event_from_cluster(cluster, event_id=f"event_{i+1}")
            if event:
                events.append(event)
        
        # Filter events with minimum photos
        events = [e for e in events if e.photo_count >= self.min_photos_per_event]
        
        # Sort by date
        events.sort(key=lambda e: e.start_date)
        
        logger.info(f"Detected {len(events)} events from {len(photos)} photos")
        return events
    
    def _cluster_by_time_gap(self, photos: List[Photo]) -> List[List[Photo]]:
        """
        Cluster photos by time gaps.
        
        Photos taken more than time_gap_hours apart are considered
        different events.
        """
        if not photos:
            return []
        
        clusters = []
        current_cluster = [photos[0]]
        gap_threshold = timedelta(hours=self.time_gap_hours)
        
        for i in range(1, len(photos)):
            time_diff = photos[i].date - photos[i-1].date
            
            if time_diff > gap_threshold:
                # Start new cluster
                clusters.append(current_cluster)
                current_cluster = [photos[i]]
            else:
                # Add to current cluster
                current_cluster.append(photos[i])
        
        # Don't forget the last cluster
        if current_cluster:
            clusters.append(current_cluster)
        
        return clusters
    
    def _cluster_by_location(self, photos: List[Photo]) -> List[List[Photo]]:
        """
        Cluster photos by geographic location.
        
        Uses DBSCAN clustering on lat/lon coordinates if sklearn is available,
        otherwise falls back to simple location-name grouping.
        """
        # Filter photos with valid coordinates
        geo_photos = [p for p in photos if p.latitude and p.longitude]
        
        if len(geo_photos) < 2:
            return [photos] if photos else []
        
        # Try to use sklearn if available (lazy import)
        if _try_import_sklearn() and np is not None and DBSCAN is not None:
            # Prepare coordinates
            coords = np.array([
                [p.latitude, p.longitude] for p in geo_photos
            ])
            
            # DBSCAN clustering
            # eps is in degrees, roughly 0.45 degrees ≈ 50km
            eps_degrees = self.location_distance_km / 111.0
            
            clustering = DBSCAN(eps=eps_degrees, min_samples=2).fit(coords)
            
            # Group photos by cluster
            clusters = defaultdict(list)
            for photo, label in zip(geo_photos, clustering.labels_):
                clusters[label].append(photo)
            
            # Add photos without coordinates to the largest cluster or separate
            no_geo_photos = [p for p in photos if not p.latitude or not p.longitude]
            if no_geo_photos:
                clusters[-2] = no_geo_photos  # Separate cluster for no-geo photos
            
            return list(clusters.values())
        else:
            # Fallback: Group by location name
            location_groups = defaultdict(list)
            for photo in photos:
                loc = photo.location or "Unknown"
                # Normalize location name
                loc_key = loc.split(",")[0].strip().lower()
                location_groups[loc_key].append(photo)
            
            return list(location_groups.values())
    
    def _create_event_from_cluster(
        self,
        photos: List[Photo],
        event_id: str,
    ) -> Optional[Event]:
        """Create an Event object from a cluster of photos."""
        if not photos:
            return None
        
        # Sort by date
        photos = sorted(photos, key=lambda p: p.date)
        
        # Determine primary location
        location = self._get_primary_location(photos)
        
        # Generate event name
        name = self._generate_event_name(photos, location)
        
        return Event(
            id=event_id,
            name=name,
            start_date=photos[0].date,
            end_date=photos[-1].date,
            location=location,
            photos=photos,
            description=self._generate_description(photos, location),
        )
    
    def _get_primary_location(self, photos: List[Photo]) -> Optional[str]:
        """Determine the primary location from photos."""
        locations = [p.location for p in photos if p.location]
        
        if not locations:
            return None
        
        # Return most common location
        from collections import Counter
        location_counts = Counter(locations)
        return location_counts.most_common(1)[0][0]
    
    def _generate_event_name(
        self,
        photos: List[Photo],
        location: Optional[str],
    ) -> str:
        """Generate a descriptive name for the event."""
        start_date = photos[0].date
        month_name = start_date.strftime("%B")
        
        if location:
            # Clean up location name
            location_short = location.split(",")[0].strip()
            return f"{month_name}: {location_short}"
        
        # Check for common labels
        all_labels = []
        for p in photos:
            all_labels.extend(p.labels)
        
        if all_labels:
            from collections import Counter
            top_label = Counter(all_labels).most_common(1)[0][0]
            return f"{month_name}: {top_label}"
        
        # Check for people
        all_people = []
        for p in photos:
            all_people.extend(p.persons)
        
        if all_people:
            from collections import Counter
            top_person = Counter(all_people).most_common(1)[0][0]
            return f"{month_name}: With {top_person}"
        
        # Fallback to date-based name
        return f"{month_name} {start_date.day}, {start_date.year}"
    
    def _generate_description(
        self,
        photos: List[Photo],
        location: Optional[str],
    ) -> str:
        """Generate a description for the event."""
        start_date = photos[0].date
        end_date = photos[-1].date
        
        duration = end_date - start_date
        
        parts = []
        
        # Date range
        if duration.days == 0:
            parts.append(f"On {start_date.strftime('%B %d, %Y')}")
        else:
            parts.append(
                f"From {start_date.strftime('%B %d')} to "
                f"{end_date.strftime('%B %d, %Y')}"
            )
        
        # Location
        if location:
            parts.append(f"in {location}")
        
        # Photo count
        parts.append(f"({len(photos)} photos)")
        
        return " ".join(parts)
    
    def detect_events_with_analysis(
        self,
        photos: List[Photo],
        analysis: Optional[PhotoAnalysis] = None,
    ) -> List[Event]:
        """
        Detect events using photo analysis insights.
        
        Uses top locations and common labels from analysis
        to enhance event detection.
        """
        # First, do standard event detection
        events = self.detect_events(photos)
        
        if analysis:
            # Use top locations to search for additional event photos
            for location, count in analysis.top_locations[:10]:
                location_photos = [
                    p for p in photos 
                    if p.location and location.lower() in p.location.lower()
                ]
                
                # Check if this location is already covered
                covered = any(
                    e.location and location.lower() in e.location.lower()
                    for e in events
                )
                
                if not covered and len(location_photos) >= self.min_photos_per_event:
                    # Create additional event
                    sub_events = self.detect_events(location_photos)
                    events.extend(sub_events)
        
        # Deduplicate events
        events = self._deduplicate_events(events)
        
        # Sort by date
        events.sort(key=lambda e: e.start_date)
        
        return events
    
    def _deduplicate_events(self, events: List[Event]) -> List[Event]:
        """Remove duplicate or overlapping events."""
        if not events:
            return []
        
        # Sort by start date
        events.sort(key=lambda e: e.start_date)
        
        unique_events = []
        for event in events:
            # Check if this event significantly overlaps with existing
            is_duplicate = False
            for existing in unique_events:
                # Check time overlap
                overlap_start = max(event.start_date, existing.start_date)
                overlap_end = min(event.end_date, existing.end_date)
                
                if overlap_start <= overlap_end:
                    # There's an overlap - check if significant
                    event_duration = (event.end_date - event.start_date).total_seconds()
                    overlap_duration = (overlap_end - overlap_start).total_seconds()
                    
                    if event_duration > 0 and overlap_duration / event_duration > 0.5:
                        is_duplicate = True
                        break
            
            if not is_duplicate:
                unique_events.append(event)
        
        return unique_events


# Export
__all__ = ["Event", "EventDetector"]
