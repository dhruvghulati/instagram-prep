"""
Timeline Generator - Creates natural language timeline summaries.

Generates human-readable timeline narratives from detected events,
suitable for sharing or creating Instagram captions.
"""

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional, Dict, Any

from src.event_detector import Event
from src.photo_selector import SelectionResult

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class TimelineEntry:
    """A single entry in the timeline."""
    month: str
    year: int
    event_name: str
    location: Optional[str]
    description: str
    photo_count: int
    selected_photo_filename: Optional[str] = None


@dataclass
class Timeline:
    """Complete timeline for a year."""
    year: int
    entries: List[TimelineEntry]
    total_events: int
    total_photos: int
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "year": self.year,
            "total_events": self.total_events,
            "total_photos": self.total_photos,
            "entries": [
                {
                    "month": e.month,
                    "year": e.year,
                    "event_name": e.event_name,
                    "location": e.location,
                    "description": e.description,
                    "photo_count": e.photo_count,
                    "selected_photo": e.selected_photo_filename,
                }
                for e in self.entries
            ],
        }


class TimelineGenerator:
    """
    Generates timeline summaries from events.
    
    Creates both structured data and natural language narratives.
    """
    
    def __init__(self, year: Optional[int] = None):
        """
        Initialize the timeline generator.
        
        Args:
            year: Year for the timeline (default: current year)
        """
        self.year = year or datetime.now().year
    
    def generate(
        self,
        events: List[Event],
        selections: Optional[List[SelectionResult]] = None,
    ) -> Timeline:
        """
        Generate a timeline from events.
        
        Args:
            events: List of detected events
            selections: Optional photo selection results
            
        Returns:
            Timeline object with entries
        """
        if not events:
            logger.warning("No events provided for timeline generation")
            return Timeline(
                year=self.year,
                entries=[],
                total_events=0,
                total_photos=0,
            )
        
        # Create selection lookup
        selection_lookup = {}
        if selections:
            for sel in selections:
                selection_lookup[sel.event.id] = sel.selected_photo.filename
        
        # Generate entries
        entries = []
        total_photos = 0
        
        for event in sorted(events, key=lambda e: e.start_date):
            entry = self._create_entry(event, selection_lookup.get(event.id))
            entries.append(entry)
            total_photos += event.photo_count
        
        timeline = Timeline(
            year=self.year,
            entries=entries,
            total_events=len(events),
            total_photos=total_photos,
        )
        
        logger.info(f"Generated timeline with {len(entries)} entries")
        return timeline
    
    def _create_entry(
        self,
        event: Event,
        selected_photo: Optional[str] = None,
    ) -> TimelineEntry:
        """Create a timeline entry from an event."""
        return TimelineEntry(
            month=event.start_date.strftime("%B"),
            year=event.start_date.year,
            event_name=event.name,
            location=event.location,
            description=event.description or self._generate_description(event),
            photo_count=event.photo_count,
            selected_photo_filename=selected_photo,
        )
    
    def _generate_description(self, event: Event) -> str:
        """Generate a description for an event."""
        parts = []
        
        # Date info
        start = event.start_date
        end = event.end_date
        
        if start.date() == end.date():
            parts.append(f"On {start.strftime('%B %d')}")
        else:
            duration = (end - start).days
            if duration <= 1:
                parts.append(f"On {start.strftime('%B %d')}")
            else:
                parts.append(f"{duration + 1} days")
        
        # Location
        if event.location:
            location_short = event.location.split(",")[0].strip()
            parts.append(f"in {location_short}")
        
        return " ".join(parts)
    
    def to_narrative(self, timeline: Timeline) -> str:
        """
        Convert timeline to a narrative text format.
        
        Returns:
            Human-readable narrative of the year
        """
        if not timeline.entries:
            return f"No memorable events captured in {timeline.year}."
        
        lines = [
            f"# My Year in Review: {timeline.year}",
            "",
            f"A journey through {timeline.total_events} memorable moments, "
            f"captured in {timeline.total_photos} photos.",
            "",
        ]
        
        # Group by month
        current_month = None
        
        for entry in timeline.entries:
            if entry.month != current_month:
                current_month = entry.month
                lines.append(f"## {entry.month}")
                lines.append("")
            
            # Event entry
            event_line = f"**{entry.event_name}**"
            if entry.location:
                event_line += f" - {entry.location}"
            
            lines.append(event_line)
            
            if entry.description:
                lines.append(f"_{entry.description}_")
            
            lines.append(f"({entry.photo_count} photos)")
            lines.append("")
        
        return "\n".join(lines)
    
    def to_markdown(self, timeline: Timeline) -> str:
        """
        Convert timeline to full markdown document.
        
        Returns:
            Markdown formatted timeline document
        """
        if not timeline.entries:
            return f"# Year in Review: {timeline.year}\n\nNo events to display."
        
        lines = [
            f"# Year in Review: {timeline.year}",
            "",
            "## Summary",
            "",
            f"- **Total Events**: {timeline.total_events}",
            f"- **Total Photos**: {timeline.total_photos}",
            "",
            "## Timeline",
            "",
        ]
        
        # Group entries by month
        months = {}
        for entry in timeline.entries:
            key = (entry.year, entry.month)
            if key not in months:
                months[key] = []
            months[key].append(entry)
        
        # Generate month sections
        for (year, month), entries in sorted(months.items()):
            lines.append(f"### {month} {year}")
            lines.append("")
            
            for entry in entries:
                lines.append(f"#### {entry.event_name}")
                
                if entry.location:
                    lines.append(f"- **Location**: {entry.location}")
                
                if entry.description:
                    lines.append(f"- **Details**: {entry.description}")
                
                lines.append(f"- **Photos**: {entry.photo_count}")
                
                if entry.selected_photo_filename:
                    lines.append(f"- **Featured Photo**: {entry.selected_photo_filename}")
                
                lines.append("")
        
        return "\n".join(lines)
    
    def to_bullet_points(self, timeline: Timeline) -> List[str]:
        """
        Convert timeline to simple bullet points.
        
        Returns:
            List of bullet point strings
        """
        bullets = []
        
        for entry in timeline.entries:
            bullet = f"{entry.month}: {entry.event_name}"
            if entry.location:
                location_short = entry.location.split(",")[0].strip()
                bullet = f"{entry.month}: {location_short}"
            bullets.append(bullet)
        
        return bullets


# Export
__all__ = ["TimelineGenerator", "Timeline", "TimelineEntry"]
