"""Settings management for the Instagram Year-in-Review Agent."""

import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


@dataclass
class Settings:
    """Application settings loaded from environment variables."""
    
    # Google Services Configuration
    google_credentials_path: str = field(
        default_factory=lambda: os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "config/credentials.json")
    )
    google_client_id: Optional[str] = field(
        default_factory=lambda: os.getenv("GOOGLE_CLIENT_ID")
    )
    google_client_secret: Optional[str] = field(
        default_factory=lambda: os.getenv("GOOGLE_CLIENT_SECRET")
    )
    google_redirect_uri: str = field(
        default_factory=lambda: os.getenv("GOOGLE_REDIRECT_URI", "http://localhost:8080")
    )
    google_photos_enabled: bool = field(
        default_factory=lambda: os.getenv("GOOGLE_PHOTOS_ENABLED", "true").lower() == "true"
    )
    
    # Smart Photo Journal MCP Configuration
    smart_photo_journal_path: str = field(
        default_factory=lambda: os.getenv(
            "SMART_PHOTO_JOURNAL_PATH", 
            "external_mcp_servers/memory-journal-mcp-server"
        )
    )
    
    # Output Configuration
    photos_folder: str = field(
        default_factory=lambda: os.getenv("PHOTOS_FOLDER", "./output/selected_photos")
    )
    album_name: str = field(
        default_factory=lambda: os.getenv("ALBUM_NAME", "Year in Review 2025")
    )
    
    # macOS Photos Integration
    use_macos_photos: bool = field(
        default_factory=lambda: os.getenv("USE_MACOS_PHOTOS", "true").lower() == "true"
    )
    
    # Event Detection Configuration
    event_time_gap_hours: int = field(
        default_factory=lambda: int(os.getenv("EVENT_TIME_GAP_HOURS", "24"))
    )
    min_photos_per_event: int = field(
        default_factory=lambda: int(os.getenv("MIN_PHOTOS_PER_EVENT", "3"))
    )
    max_events_to_select: int = field(
        default_factory=lambda: int(os.getenv("MAX_EVENTS_TO_SELECT", "12"))
    )
    
    # Timeline Generation
    year_to_review: int = field(
        default_factory=lambda: int(os.getenv("YEAR_TO_REVIEW", "2025"))
    )
    
    # Paths
    project_root: Path = field(default_factory=lambda: Path(__file__).parent.parent)
    
    def __post_init__(self):
        """Ensure directories exist."""
        photos_path = Path(self.photos_folder)
        if not photos_path.is_absolute():
            photos_path = self.project_root / photos_path
        photos_path.mkdir(parents=True, exist_ok=True)
        
        output_path = self.project_root / "output"
        output_path.mkdir(parents=True, exist_ok=True)
    
    @property
    def output_dir(self) -> Path:
        """Get the output directory path."""
        return self.project_root / "output"
    
    @property
    def selected_photos_dir(self) -> Path:
        """Get the selected photos directory path."""
        photos_path = Path(self.photos_folder)
        if not photos_path.is_absolute():
            return self.project_root / photos_path
        return photos_path


# Singleton instance
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get the settings singleton instance."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
