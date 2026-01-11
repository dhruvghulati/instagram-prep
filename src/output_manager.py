"""
Output Manager - Handles all output file generation and organization.

Manages:
- Downloading/copying selected photos
- Generating output files (JSON, Markdown, text)
- Creating album structure
- Integration with macOS Photos
"""

import json
import logging
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Any

from src.mcp_integrations.mcp_photo_client import Photo
from src.event_detector import Event
from src.photo_selector import SelectionResult
from src.timeline_generator import Timeline
from src.instagram_generator import InstagramPost

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class OutputPaths:
    """Paths to all generated output files."""
    instagram_post: Path
    selected_photos_json: Path
    timeline_markdown: Path
    photos_dir: Path
    summary_json: Path


class OutputManager:
    """
    Manages output generation for the Year-in-Review agent.
    
    Creates organized output including:
    - Instagram caption text file
    - Selected photos metadata JSON
    - Timeline markdown document
    - Copied photos in organized structure
    """
    
    def __init__(
        self,
        output_dir: Optional[Path] = None,
        album_name: str = "Year in Review 2025",
    ):
        """
        Initialize the output manager.
        
        Args:
            output_dir: Directory for output files (default: ./output)
            album_name: Name for the photo album
        """
        self.output_dir = Path(output_dir) if output_dir else Path("output")
        self.album_name = album_name
        self.photos_dir = self.output_dir / "selected_photos"
        
        # Ensure directories exist
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.photos_dir.mkdir(parents=True, exist_ok=True)
    
    def generate_all_outputs(
        self,
        selections: List[SelectionResult],
        timeline: Timeline,
        instagram_post: InstagramPost,
        copy_photos: bool = True,
    ) -> OutputPaths:
        """
        Generate all output files.
        
        Args:
            selections: Photo selection results
            timeline: Generated timeline
            instagram_post: Instagram post content
            copy_photos: Whether to copy selected photos
            
        Returns:
            OutputPaths with paths to all generated files
        """
        logger.info("Generating all output files...")
        
        # Generate each output
        instagram_path = self.save_instagram_post(instagram_post)
        photos_json_path = self.save_selected_photos_json(selections)
        timeline_path = self.save_timeline_markdown(timeline)
        summary_path = self.save_summary_json(selections, timeline, instagram_post)
        
        # Copy photos if requested
        if copy_photos:
            self.copy_selected_photos(selections)
        
        paths = OutputPaths(
            instagram_post=instagram_path,
            selected_photos_json=photos_json_path,
            timeline_markdown=timeline_path,
            photos_dir=self.photos_dir,
            summary_json=summary_path,
        )
        
        logger.info(f"All outputs saved to: {self.output_dir}")
        return paths
    
    def save_instagram_post(self, post: InstagramPost) -> Path:
        """Save Instagram post caption to text file."""
        path = self.output_dir / "instagram_post.txt"
        
        content = [
            "=" * 50,
            "INSTAGRAM POST - COPY BELOW",
            "=" * 50,
            "",
            post.full_text,
            "",
            "=" * 50,
            f"Photo count: {post.photo_count}",
            f"Hashtags: {len(post.hashtags)}",
            "=" * 50,
        ]
        
        path.write_text("\n".join(content))
        logger.info(f"Instagram post saved: {path}")
        return path
    
    def save_selected_photos_json(
        self,
        selections: List[SelectionResult],
    ) -> Path:
        """Save selected photos metadata to JSON."""
        path = self.output_dir / "selected_photos.json"
        
        data = {
            "generated_at": datetime.now().isoformat(),
            "album_name": self.album_name,
            "total_events": len(selections),
            "photos": [
                {
                    "event_id": sel.event.id,
                    "event_name": sel.event.name,
                    "event_date": sel.event.start_date.isoformat(),
                    "location": sel.event.location,
                    "photo": sel.selected_photo.to_dict(),
                    "selection_score": sel.score,
                    "selection_reason": sel.reason,
                }
                for sel in selections
            ],
        }
        
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False))
        logger.info(f"Selected photos JSON saved: {path}")
        return path
    
    def save_timeline_markdown(self, timeline: Timeline) -> Path:
        """Save timeline to markdown file."""
        from src.timeline_generator import TimelineGenerator
        
        path = self.output_dir / "timeline_summary.md"
        
        generator = TimelineGenerator(year=timeline.year)
        markdown_content = generator.to_markdown(timeline)
        
        path.write_text(markdown_content)
        logger.info(f"Timeline markdown saved: {path}")
        return path
    
    def save_summary_json(
        self,
        selections: List[SelectionResult],
        timeline: Timeline,
        post: InstagramPost,
    ) -> Path:
        """Save complete summary to JSON."""
        path = self.output_dir / "summary.json"
        
        data = {
            "generated_at": datetime.now().isoformat(),
            "album_name": self.album_name,
            "statistics": {
                "total_events": len(selections),
                "total_photos_selected": len(selections),
                "timeline_entries": len(timeline.entries),
                "hashtags_count": len(post.hashtags),
            },
            "timeline": timeline.to_dict(),
            "instagram": post.to_dict(),
            "events": [
                {
                    "id": sel.event.id,
                    "name": sel.event.name,
                    "date": sel.event.start_date.isoformat(),
                    "location": sel.event.location,
                    "photo_count": sel.event.photo_count,
                    "selected_photo": sel.selected_photo.filename,
                }
                for sel in selections
            ],
        }
        
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False))
        logger.info(f"Summary JSON saved: {path}")
        return path
    
    def copy_selected_photos(
        self,
        selections: List[SelectionResult],
    ) -> List[Path]:
        """
        Copy selected photos to output directory.
        
        Args:
            selections: Photo selection results
            
        Returns:
            List of paths to copied photos
        """
        copied_paths = []
        
        for i, sel in enumerate(selections, 1):
            photo = sel.selected_photo
            source_path = Path(photo.path)
            
            if not source_path.exists():
                logger.warning(f"Photo not found: {source_path}")
                continue
            
            # Create organized filename: 01_January_LocationName.jpg
            month = sel.event.start_date.strftime("%B")
            
            if sel.event.location:
                location_clean = sel.event.location.split(",")[0].strip()
                location_clean = "".join(
                    c for c in location_clean if c.isalnum() or c in " _-"
                ).strip()
            else:
                location_clean = "Event"
            
            # Get extension
            ext = source_path.suffix or ".jpg"
            
            # New filename
            new_name = f"{i:02d}_{month}_{location_clean}{ext}"
            dest_path = self.photos_dir / new_name
            
            try:
                shutil.copy2(source_path, dest_path)
                copied_paths.append(dest_path)
                logger.info(f"Copied: {photo.filename} -> {new_name}")
            except Exception as e:
                logger.error(f"Failed to copy {photo.filename}: {e}")
        
        logger.info(f"Copied {len(copied_paths)} photos to {self.photos_dir}")
        return copied_paths
    
    def get_photo_paths_for_album(
        self,
        selections: List[SelectionResult],
    ) -> List[str]:
        """
        Get list of photo paths for album creation.
        
        Checks if photos exist in copied location or uses original paths.
        
        Returns:
            List of absolute file paths
        """
        paths = []
        
        # First check copied photos
        if self.photos_dir.exists():
            copied_files = list(self.photos_dir.glob("*"))
            if len(copied_files) == len(selections):
                # Use copied photos
                paths = [str(p.absolute()) for p in sorted(copied_files)]
                return paths
        
        # Fall back to original paths
        for sel in selections:
            if sel.selected_photo.path:
                paths.append(sel.selected_photo.path)
        
        return paths
    
    def create_album_ready_folder(
        self,
        selections: List[SelectionResult],
    ) -> Path:
        """
        Create a folder structure ready for album import.
        
        Copies photos and creates a manifest file.
        
        Returns:
            Path to the album-ready folder
        """
        # Create album folder
        album_folder = self.output_dir / "album_ready"
        album_folder.mkdir(exist_ok=True)
        
        # Copy photos
        self.photos_dir = album_folder / "photos"
        self.photos_dir.mkdir(exist_ok=True)
        
        copied = self.copy_selected_photos(selections)
        
        # Create manifest
        manifest = {
            "album_name": self.album_name,
            "created_at": datetime.now().isoformat(),
            "photo_count": len(copied),
            "photos": [str(p.name) for p in copied],
        }
        
        manifest_path = album_folder / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2))
        
        logger.info(f"Album-ready folder created: {album_folder}")
        return album_folder
    
    def print_summary(
        self,
        selections: List[SelectionResult],
        timeline: Timeline,
        paths: OutputPaths,
    ) -> None:
        """Print a summary of what was generated."""
        print("\n" + "=" * 60)
        print("YEAR IN REVIEW - GENERATION COMPLETE")
        print("=" * 60)
        print(f"\nAlbum: {self.album_name}")
        print(f"Year: {timeline.year}")
        print(f"Events: {len(selections)}")
        print(f"Photos selected: {len(selections)}")
        print("\nGenerated files:")
        print(f"  📝 {paths.instagram_post}")
        print(f"  📋 {paths.selected_photos_json}")
        print(f"  📖 {paths.timeline_markdown}")
        print(f"  📁 {paths.photos_dir}/")
        print("\nNext steps:")
        print("  1. Review the selected photos")
        print("  2. Copy the Instagram caption from instagram_post.txt")
        print("  3. The album will be created in macOS Photos")
        print("  4. Once synced to iPhone, upload to Instagram!")
        print("=" * 60 + "\n")


# Export
__all__ = ["OutputManager", "OutputPaths"]
