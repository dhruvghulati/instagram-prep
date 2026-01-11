"""
Photo Selector - Chooses representative photos for each event.

Selects the best photo from each event based on various criteria:
- Photo quality indicators
- Metadata completeness (location, people, labels)
- Temporal position (middle of event)
- Uniqueness
"""

import logging
from dataclasses import dataclass
from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime

from src.mcp_integrations.mcp_photo_client import Photo
from src.event_detector import Event

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class SelectionResult:
    """Result of photo selection for an event."""
    event: Event
    selected_photo: Photo
    score: float
    reason: str


class PhotoSelector:
    """
    Selects the best representative photo for each event.
    
    Uses a scoring system based on:
    - Metadata richness (location, people, labels)
    - Temporal position (prefers middle of event)
    - Filename patterns (avoids screenshots, duplicates)
    """
    
    def __init__(
        self,
        prefer_location: bool = True,
        prefer_people: bool = True,
        prefer_center: bool = True,
    ):
        """
        Initialize the photo selector.
        
        Args:
            prefer_location: Give higher score to photos with location
            prefer_people: Give higher score to photos with people
            prefer_center: Prefer photos from middle of event
        """
        self.prefer_location = prefer_location
        self.prefer_people = prefer_people
        self.prefer_center = prefer_center
    
    def select_photos(self, events: List[Event]) -> List[SelectionResult]:
        """
        Select one representative photo for each event.
        
        Args:
            events: List of detected events
            
        Returns:
            List of SelectionResult with selected photos
        """
        results = []
        
        for event in events:
            if not event.photos:
                logger.warning(f"Event {event.id} has no photos, skipping")
                continue
            
            selected, score, reason = self._select_best_photo(event)
            
            results.append(SelectionResult(
                event=event,
                selected_photo=selected,
                score=score,
                reason=reason,
            ))
            
            logger.info(
                f"Selected '{selected.filename}' for event '{event.name}' "
                f"(score: {score:.2f}, reason: {reason})"
            )
        
        return results
    
    def _select_best_photo(
        self,
        event: Event,
    ) -> Tuple[Photo, float, str]:
        """
        Select the best photo from an event.
        
        Returns:
            Tuple of (selected_photo, score, reason)
        """
        photos = event.photos
        
        if len(photos) == 1:
            return photos[0], 1.0, "Only photo in event"
        
        # Score each photo
        scored_photos = []
        for photo in photos:
            score, reasons = self._score_photo(photo, event)
            scored_photos.append((photo, score, reasons))
        
        # Sort by score (highest first)
        scored_photos.sort(key=lambda x: x[1], reverse=True)
        
        best_photo, best_score, best_reasons = scored_photos[0]
        
        return best_photo, best_score, ", ".join(best_reasons)
    
    def _score_photo(
        self,
        photo: Photo,
        event: Event,
    ) -> Tuple[float, List[str]]:
        """
        Score a photo based on various criteria.
        
        Returns:
            Tuple of (score, list of reasons)
        """
        score = 0.0
        reasons = []
        
        # 1. Location metadata (0-25 points)
        if self.prefer_location and photo.location:
            score += 25
            reasons.append("has location")
        
        # 2. People in photo (0-20 points)
        if self.prefer_people and photo.persons:
            score += min(20, len(photo.persons) * 10)
            reasons.append(f"{len(photo.persons)} people")
        
        # 3. Labels/keywords (0-15 points)
        label_count = len(photo.labels) + len(photo.keywords)
        if label_count > 0:
            score += min(15, label_count * 3)
            reasons.append(f"{label_count} labels")
        
        # 4. Temporal position - prefer middle of event (0-20 points)
        if self.prefer_center and len(event.photos) > 2:
            position_score = self._temporal_position_score(photo, event)
            score += position_score * 20
            if position_score > 0.7:
                reasons.append("center of event")
        
        # 5. Filename quality (0-10 points)
        filename_score = self._filename_quality_score(photo.filename)
        score += filename_score * 10
        if filename_score < 0.5:
            reasons.append("low filename quality")
        
        # 6. Coordinates available (0-10 points)
        if photo.latitude and photo.longitude:
            score += 10
            reasons.append("has GPS")
        
        return score, reasons
    
    def _temporal_position_score(self, photo: Photo, event: Event) -> float:
        """
        Score based on how central the photo is in the event timeline.
        
        Returns a score from 0.0 to 1.0 (1.0 = exactly in middle)
        """
        if len(event.photos) < 3:
            return 0.5
        
        start = event.start_date.timestamp()
        end = event.end_date.timestamp()
        photo_time = photo.date.timestamp()
        
        if end == start:
            return 1.0
        
        # Calculate how close to center
        center = (start + end) / 2
        max_distance = (end - start) / 2
        distance = abs(photo_time - center)
        
        # Normalize: 1.0 at center, 0.0 at edges
        return max(0.0, 1.0 - (distance / max_distance))
    
    def _filename_quality_score(self, filename: str) -> float:
        """
        Score based on filename patterns.
        
        Lower scores for:
        - Screenshots
        - Duplicates (copy, edited)
        - System files
        
        Returns a score from 0.0 to 1.0
        """
        if not filename:
            return 0.5
        
        filename_lower = filename.lower()
        
        # Negative indicators
        negative_patterns = [
            "screenshot", "screen shot", "copy", "edited",
            "duplicate", "temp", "tmp", "untitled",
            ".aae", ".mov", ".mp4"  # Video files
        ]
        
        for pattern in negative_patterns:
            if pattern in filename_lower:
                return 0.2
        
        # Positive indicators
        positive_patterns = ["img_", "photo", "dsc", "pic_"]
        
        for pattern in positive_patterns:
            if pattern in filename_lower:
                return 1.0
        
        return 0.7  # Neutral
    
    def select_top_n_per_event(
        self,
        events: List[Event],
        n: int = 3,
    ) -> Dict[str, List[Photo]]:
        """
        Select top N photos for each event.
        
        Useful for providing alternatives or creating galleries.
        
        Args:
            events: List of events
            n: Number of photos to select per event
            
        Returns:
            Dictionary mapping event_id to list of selected photos
        """
        result = {}
        
        for event in events:
            if not event.photos:
                continue
            
            # Score all photos
            scored = []
            for photo in event.photos:
                score, _ = self._score_photo(photo, event)
                scored.append((photo, score))
            
            # Sort and take top N
            scored.sort(key=lambda x: x[1], reverse=True)
            result[event.id] = [photo for photo, _ in scored[:n]]
        
        return result
    
    def get_selection_summary(
        self,
        results: List[SelectionResult],
    ) -> Dict[str, Any]:
        """
        Generate a summary of the selection process.
        
        Returns:
            Dictionary with selection statistics
        """
        if not results:
            return {"total_events": 0, "total_photos_selected": 0}
        
        avg_score = sum(r.score for r in results) / len(results)
        
        locations_selected = sum(
            1 for r in results if r.selected_photo.location
        )
        
        people_selected = sum(
            1 for r in results if r.selected_photo.persons
        )
        
        return {
            "total_events": len(results),
            "total_photos_selected": len(results),
            "average_score": round(avg_score, 2),
            "photos_with_location": locations_selected,
            "photos_with_people": people_selected,
            "events": [
                {
                    "event_name": r.event.name,
                    "selected_photo": r.selected_photo.filename,
                    "score": round(r.score, 2),
                    "reason": r.reason,
                }
                for r in results
            ],
        }


# Export
__all__ = ["PhotoSelector", "SelectionResult"]
