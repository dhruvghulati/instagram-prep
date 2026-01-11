#!/usr/bin/env python3
"""
Instagram Year-in-Review Photo Agent

Main entry point for the agent that:
1. Analyzes your photo library from the past year
2. Identifies key events and selects representative photos
3. Generates a timeline summary and Instagram caption
4. Creates an album in macOS Photos that syncs to iPhone

Usage:
    python main.py
    python main.py --year 2025 --max-events 12
    python main.py --album-name "My Year 2025" --no-sync
"""

import argparse
import logging
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from config.settings import get_settings
from src.mcp_integrations.mcp_photo_client import MCPPhotoClient, Photo
from src.mcp_integrations.macos_photos_integration import (
    MacOSPhotosIntegration,
    sync_photos_to_iphone,
)
from src.event_detector import EventDetector
from src.photo_selector import PhotoSelector
from src.timeline_generator import TimelineGenerator
from src.instagram_generator import InstagramGenerator
from src.output_manager import OutputManager


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("year_in_review.log"),
    ],
)
logger = logging.getLogger(__name__)


class YearInReviewAgent:
    """
    Main agent that orchestrates the year-in-review photo analysis.
    
    Workflow:
    1. Fetch photos from the last year (via MCP or direct)
    2. Detect distinct events using time-gap clustering
    3. Select one representative photo per event
    4. Generate timeline summary
    5. Create Instagram-ready caption
    6. Create album in macOS Photos (syncs to iPhone)
    """
    
    def __init__(
        self,
        year: int = None,
        max_events: int = 12,
        album_name: str = None,
        time_gap_hours: int = 24,
        min_photos_per_event: int = 3,
    ):
        """
        Initialize the Year-in-Review agent.
        
        Args:
            year: Year to analyze (default: current year)
            max_events: Maximum number of events to include
            album_name: Name for the photo album
            time_gap_hours: Hours between photos to consider new event
            min_photos_per_event: Minimum photos for an event to be valid
        """
        settings = get_settings()
        
        self.year = year or settings.year_to_review
        self.max_events = max_events
        self.album_name = album_name or settings.album_name
        self.time_gap_hours = time_gap_hours
        self.min_photos_per_event = min_photos_per_event
        
        # Initialize components
        self.mcp_client = MCPPhotoClient()
        self.event_detector = EventDetector(
            time_gap_hours=time_gap_hours,
            min_photos_per_event=min_photos_per_event,
        )
        self.photo_selector = PhotoSelector()
        self.timeline_generator = TimelineGenerator(year=self.year)
        self.instagram_generator = InstagramGenerator()
        self.output_manager = OutputManager(album_name=self.album_name)
        self.photos_integration = MacOSPhotosIntegration()
        
        logger.info(f"Year-in-Review Agent initialized for {self.year}")
    
    def run(
        self,
        sync_to_photos: bool = True,
        copy_photos: bool = True,
    ) -> bool:
        """
        Run the complete year-in-review workflow.
        
        Args:
            sync_to_photos: Whether to sync to macOS Photos app
            copy_photos: Whether to copy selected photos to output
            
        Returns:
            True if successful, False otherwise
        """
        print("\n" + "=" * 60)
        print(f"🎬 YEAR IN REVIEW: {self.year}")
        print("=" * 60 + "\n")
        
        try:
            # Step 1: Fetch photos from the last year
            print("📷 Step 1: Fetching photos from the last year...")
            photos = self._fetch_photos()
            
            if not photos:
                print("❌ No photos found for the specified period.")
                print("   Make sure your Photos library is accessible.")
                return False
            
            print(f"   Found {len(photos)} photos")
            
            # Step 2: Analyze photo patterns
            print("\n📊 Step 2: Analyzing photo patterns...")
            analysis = self.mcp_client.analyze_photo_patterns(
                start_date=datetime(self.year, 1, 1),
                end_date=datetime(self.year, 12, 31, 23, 59, 59),
            )
            
            if analysis.top_locations:
                print(f"   Top locations: {', '.join([loc for loc, _ in analysis.top_locations[:5]])}")
            
            # Step 3: Detect events
            print("\n🎯 Step 3: Detecting events...")
            events = self.event_detector.detect_events_with_analysis(photos, analysis)
            
            if not events:
                print("❌ No events detected. Try adjusting the time gap threshold.")
                return False
            
            print(f"   Detected {len(events)} events")
            
            # Limit to max events
            if len(events) > self.max_events:
                # Keep the most significant events (by photo count)
                events.sort(key=lambda e: e.photo_count, reverse=True)
                events = events[:self.max_events]
                events.sort(key=lambda e: e.start_date)
                print(f"   Limited to top {self.max_events} events")
            
            # Step 4: Select photos
            print("\n🌟 Step 4: Selecting representative photos...")
            selections = self.photo_selector.select_photos(events)
            print(f"   Selected {len(selections)} photos")
            
            # Step 5: Generate timeline
            print("\n📅 Step 5: Generating timeline...")
            timeline = self.timeline_generator.generate(events, selections)
            
            # Step 6: Generate Instagram content
            print("\n📱 Step 6: Creating Instagram content...")
            instagram_post = self.instagram_generator.generate_post(timeline)
            
            # Step 7: Save all outputs
            print("\n💾 Step 7: Saving output files...")
            output_paths = self.output_manager.generate_all_outputs(
                selections=selections,
                timeline=timeline,
                instagram_post=instagram_post,
                copy_photos=copy_photos,
            )
            
            # Step 8: Sync to macOS Photos (optional)
            if sync_to_photos:
                print("\n📲 Step 8: Syncing to macOS Photos...")
                self._sync_to_photos(selections)
            
            # Print summary
            self.output_manager.print_summary(selections, timeline, output_paths)
            
            return True
            
        except Exception as e:
            logger.exception(f"Error during year-in-review generation: {e}")
            print(f"\n❌ Error: {e}")
            return False
    
    def _fetch_photos(self) -> list:
        """Fetch photos from the configured year."""
        start_date = datetime(self.year, 1, 1)
        end_date = datetime(self.year, 12, 31, 23, 59, 59)
        
        return self.mcp_client.smart_photo_journal.get_all_photos(
            start_date=start_date,
            end_date=end_date,
        )
    
    def _sync_to_photos(self, selections) -> None:
        """Sync selected photos to macOS Photos app."""
        if not self.photos_integration.is_available():
            print("   ⚠️ macOS Photos integration not available")
            print("   Photos have been copied to output/selected_photos/")
            return
        
        # Get photo paths
        photo_paths = self.output_manager.get_photo_paths_for_album(selections)
        
        if not photo_paths:
            print("   ⚠️ No photo paths available for sync")
            return
        
        result = sync_photos_to_iphone(photo_paths, self.album_name)
        
        if result.success:
            print(f"   ✅ Album '{self.album_name}' created!")
            print("   📱 Will sync to iPhone via iCloud Photos")
        else:
            print(f"   ⚠️ Could not create album: {result.message}")
            print("   Photos are available in output/selected_photos/")


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Generate a Year-in-Review photo album for Instagram",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python main.py
    python main.py --year 2024 --max-events 10
    python main.py --album-name "2025 Highlights" --no-sync
        """,
    )
    
    parser.add_argument(
        "--year",
        type=int,
        default=None,
        help="Year to review (default: current year)",
    )
    
    parser.add_argument(
        "--max-events",
        type=int,
        default=12,
        help="Maximum number of events to include (default: 12)",
    )
    
    parser.add_argument(
        "--album-name",
        type=str,
        default=None,
        help="Name for the photo album (default: 'Year in Review YYYY')",
    )
    
    parser.add_argument(
        "--time-gap",
        type=int,
        default=24,
        help="Hours between photos to consider new event (default: 24)",
    )
    
    parser.add_argument(
        "--min-photos",
        type=int,
        default=3,
        help="Minimum photos for an event to be included (default: 3)",
    )
    
    parser.add_argument(
        "--no-sync",
        action="store_true",
        help="Don't sync to macOS Photos app",
    )
    
    parser.add_argument(
        "--no-copy",
        action="store_true",
        help="Don't copy photos to output directory",
    )
    
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose logging",
    )
    
    return parser.parse_args()


def main():
    """Main entry point."""
    args = parse_args()
    
    # Set logging level
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Create and run agent
    agent = YearInReviewAgent(
        year=args.year,
        max_events=args.max_events,
        album_name=args.album_name,
        time_gap_hours=args.time_gap,
        min_photos_per_event=args.min_photos,
    )
    
    success = agent.run(
        sync_to_photos=not args.no_sync,
        copy_photos=not args.no_copy,
    )
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
