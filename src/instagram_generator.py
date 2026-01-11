"""
Instagram Generator - Creates Instagram-ready captions and content.

Formats timeline data into engaging Instagram post captions
with appropriate styling, emojis, and hashtags.
"""

import logging
from dataclasses import dataclass
from typing import List, Optional, Dict, Any
from datetime import datetime

from src.timeline_generator import Timeline, TimelineEntry

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Month to emoji mapping
MONTH_EMOJIS = {
    "January": "❄️",
    "February": "💕",
    "March": "🌸",
    "April": "🌷",
    "May": "🌺",
    "June": "☀️",
    "July": "🏖️",
    "August": "🌻",
    "September": "🍂",
    "October": "🎃",
    "November": "🍁",
    "December": "🎄",
}

# Location category emojis
LOCATION_EMOJIS = {
    "beach": "🏖️",
    "mountain": "⛰️",
    "city": "🏙️",
    "restaurant": "🍽️",
    "home": "🏠",
    "park": "🌳",
    "museum": "🏛️",
    "airport": "✈️",
    "hotel": "🏨",
    "default": "📍",
}

# Activity/label emojis
ACTIVITY_EMOJIS = {
    "birthday": "🎂",
    "wedding": "💒",
    "party": "🎉",
    "travel": "✈️",
    "food": "🍕",
    "concert": "🎵",
    "sports": "⚽",
    "hiking": "🥾",
    "swimming": "🏊",
    "family": "👨‍👩‍👧‍👦",
    "friends": "👯",
    "graduation": "🎓",
    "christmas": "🎄",
    "new year": "🎆",
    "default": "📸",
}


@dataclass
class InstagramPost:
    """Instagram post content."""
    caption: str
    hashtags: List[str]
    full_text: str  # Caption + hashtags combined
    photo_count: int
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "caption": self.caption,
            "hashtags": self.hashtags,
            "full_text": self.full_text,
            "photo_count": self.photo_count,
        }


class InstagramGenerator:
    """
    Generates Instagram-ready content from timeline data.
    
    Creates engaging captions with emojis, formatting,
    and relevant hashtags.
    """
    
    def __init__(
        self,
        max_hashtags: int = 20,
        include_emojis: bool = True,
        style: str = "casual",  # casual, professional, minimal
    ):
        """
        Initialize the Instagram generator.
        
        Args:
            max_hashtags: Maximum number of hashtags to include
            include_emojis: Whether to include emojis
            style: Caption style (casual, professional, minimal)
        """
        self.max_hashtags = max_hashtags
        self.include_emojis = include_emojis
        self.style = style
    
    def generate_post(self, timeline: Timeline) -> InstagramPost:
        """
        Generate an Instagram post from a timeline.
        
        Args:
            timeline: Timeline object with events
            
        Returns:
            InstagramPost with caption and hashtags
        """
        if not timeline.entries:
            return InstagramPost(
                caption="Reflecting on the memories...",
                hashtags=["#memories", "#yearinreview"],
                full_text="Reflecting on the memories... #memories #yearinreview",
                photo_count=0,
            )
        
        # Generate caption based on style
        if self.style == "minimal":
            caption = self._generate_minimal_caption(timeline)
        elif self.style == "professional":
            caption = self._generate_professional_caption(timeline)
        else:
            caption = self._generate_casual_caption(timeline)
        
        # Generate hashtags
        hashtags = self._generate_hashtags(timeline)
        
        # Combine
        hashtag_text = " ".join(hashtags)
        full_text = f"{caption}\n\n.\n.\n.\n\n{hashtag_text}"
        
        return InstagramPost(
            caption=caption,
            hashtags=hashtags,
            full_text=full_text,
            photo_count=timeline.total_photos,
        )
    
    def _generate_casual_caption(self, timeline: Timeline) -> str:
        """Generate a casual, friendly caption."""
        lines = []
        
        # Opening
        year = timeline.year
        emoji = "✨" if self.include_emojis else ""
        lines.append(f"{year} wrapped {emoji}")
        lines.append("")
        
        # Subtitle
        lines.append(
            f"A year of adventures, memories, and {timeline.total_photos} photos "
            f"that tell the story {'📸' if self.include_emojis else ''}"
        )
        lines.append("")
        
        # Event highlights
        for entry in timeline.entries[:12]:  # Limit to 12 entries
            emoji = self._get_entry_emoji(entry) if self.include_emojis else "•"
            
            if entry.location:
                location_short = entry.location.split(",")[0].strip()
                lines.append(f"{emoji} {entry.month}: {location_short}")
            else:
                lines.append(f"{emoji} {entry.month}: {entry.event_name}")
        
        lines.append("")
        
        # Closing
        if self.include_emojis:
            lines.append(f"Here's to more adventures in {year + 1}! 🥂")
        else:
            lines.append(f"Here's to more adventures in {year + 1}!")
        
        return "\n".join(lines)
    
    def _generate_professional_caption(self, timeline: Timeline) -> str:
        """Generate a more professional, polished caption."""
        lines = []
        
        year = timeline.year
        
        lines.append(f"Reflecting on {year}")
        lines.append("")
        lines.append(
            f"This year brought {timeline.total_events} memorable experiences "
            f"across {len(self._get_unique_locations(timeline))} destinations."
        )
        lines.append("")
        
        # Highlight top locations
        locations = self._get_unique_locations(timeline)
        if locations:
            location_text = ", ".join(locations[:5])
            lines.append(f"Highlights: {location_text}")
            lines.append("")
        
        lines.append(f"Looking forward to what {year + 1} brings.")
        
        return "\n".join(lines)
    
    def _generate_minimal_caption(self, timeline: Timeline) -> str:
        """Generate a minimal, aesthetic caption."""
        year = timeline.year
        
        locations = self._get_unique_locations(timeline)
        location_text = " → ".join(locations[:6]) if locations else "memories"
        
        return f"{year}\n\n{location_text}"
    
    def _get_entry_emoji(self, entry: TimelineEntry) -> str:
        """Get appropriate emoji for a timeline entry."""
        # Check month emoji
        month_emoji = MONTH_EMOJIS.get(entry.month, "📅")
        
        # Check if location suggests a specific emoji
        if entry.location:
            location_lower = entry.location.lower()
            for keyword, emoji in LOCATION_EMOJIS.items():
                if keyword in location_lower:
                    return emoji
        
        # Check event name for activity
        event_lower = entry.event_name.lower()
        for keyword, emoji in ACTIVITY_EMOJIS.items():
            if keyword in event_lower:
                return emoji
        
        return month_emoji
    
    def _get_unique_locations(self, timeline: Timeline) -> List[str]:
        """Extract unique locations from timeline."""
        locations = []
        seen = set()
        
        for entry in timeline.entries:
            if entry.location:
                # Get short location name
                location_short = entry.location.split(",")[0].strip()
                if location_short.lower() not in seen:
                    locations.append(location_short)
                    seen.add(location_short.lower())
        
        return locations
    
    def _generate_hashtags(self, timeline: Timeline) -> List[str]:
        """Generate relevant hashtags for the post."""
        hashtags = set()
        
        # Core hashtags
        core_tags = [
            f"#{timeline.year}wrapped",
            "#yearinreview",
            "#photodump",
            "#memories",
            "#throwback",
        ]
        hashtags.update(core_tags)
        
        # Location-based hashtags
        for entry in timeline.entries:
            if entry.location:
                location_short = entry.location.split(",")[0].strip()
                # Clean and format
                tag = location_short.replace(" ", "").replace("-", "")
                if len(tag) > 2:
                    hashtags.add(f"#{tag.lower()}")
        
        # Month hashtags for entries
        months_covered = set(entry.month.lower() for entry in timeline.entries)
        for month in months_covered:
            hashtags.add(f"#{month}")
        
        # Travel related if multiple locations
        unique_locations = self._get_unique_locations(timeline)
        if len(unique_locations) > 2:
            hashtags.update(["#travel", "#wanderlust", "#travelgram"])
        
        # Generic photo hashtags
        photo_tags = [
            "#photography",
            "#photooftheday",
            "#instagood",
            "#picoftheday",
        ]
        hashtags.update(photo_tags)
        
        # Convert to sorted list and limit
        sorted_tags = sorted(list(hashtags))
        return sorted_tags[:self.max_hashtags]
    
    def generate_carousel_captions(
        self,
        timeline: Timeline,
    ) -> List[str]:
        """
        Generate individual captions for a carousel post.
        
        Each slide can have its own caption describing that event.
        
        Returns:
            List of captions, one per event
        """
        captions = []
        
        for i, entry in enumerate(timeline.entries):
            emoji = self._get_entry_emoji(entry) if self.include_emojis else ""
            
            if entry.location:
                location_short = entry.location.split(",")[0].strip()
                caption = f"{emoji} {entry.month}: {location_short}"
            else:
                caption = f"{emoji} {entry.event_name}"
            
            captions.append(caption)
        
        return captions
    
    def generate_story_slides(
        self,
        timeline: Timeline,
    ) -> List[Dict[str, str]]:
        """
        Generate content for Instagram Stories.
        
        Each story slide has a title and subtitle.
        
        Returns:
            List of slide content dictionaries
        """
        slides = []
        
        # Intro slide
        slides.append({
            "title": f"{timeline.year} WRAPPED",
            "subtitle": f"{timeline.total_events} moments • {timeline.total_photos} photos",
            "type": "intro",
        })
        
        # Event slides
        for entry in timeline.entries[:10]:  # Limit for stories
            emoji = self._get_entry_emoji(entry) if self.include_emojis else ""
            
            slides.append({
                "title": f"{emoji} {entry.month.upper()}",
                "subtitle": entry.location or entry.event_name,
                "type": "event",
                "photo": entry.selected_photo_filename,
            })
        
        # Outro slide
        slides.append({
            "title": "THAT'S A WRAP",
            "subtitle": f"See you in {timeline.year + 1}! 🎉" if self.include_emojis else f"See you in {timeline.year + 1}!",
            "type": "outro",
        })
        
        return slides


# Export
__all__ = ["InstagramGenerator", "InstagramPost"]
