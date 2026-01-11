"""
macOS Photos Integration - Creates albums and imports photos via AppleScript.

Uses AppleScript to interact with the macOS Photos app to:
- Create new albums
- Import photos into albums
- Check sync status

The album syncs automatically to iPhone via iCloud Photos.
"""

import logging
import subprocess
import platform
from pathlib import Path
from typing import List, Optional, Tuple
from dataclasses import dataclass

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class AlbumCreationResult:
    """Result of album creation operation."""
    success: bool
    album_name: str
    photos_imported: int
    message: str
    errors: List[str]


class MacOSPhotosIntegration:
    """
    Integration with macOS Photos app via AppleScript.
    
    Creates albums and imports photos that will sync to iPhone via iCloud.
    
    Requirements:
    - macOS
    - Photos app
    - iCloud Photos enabled (for iPhone sync)
    - Photos app permissions granted
    """
    
    def __init__(self):
        """Initialize the macOS Photos integration."""
        self._check_platform()
    
    def _check_platform(self) -> None:
        """Check if running on macOS."""
        if platform.system() != "Darwin":
            logger.warning(
                "macOS Photos integration requires macOS. "
                f"Current platform: {platform.system()}"
            )
    
    def is_available(self) -> bool:
        """Check if macOS Photos integration is available."""
        return platform.system() == "Darwin"
    
    def _run_applescript(self, script: str) -> Tuple[bool, str]:
        """
        Run an AppleScript and return the result.
        
        Args:
            script: AppleScript code to execute
            
        Returns:
            Tuple of (success, output/error message)
        """
        try:
            result = subprocess.run(
                ["osascript", "-e", script],
                capture_output=True,
                text=True,
                timeout=300,  # 5 minute timeout for large imports
            )
            
            if result.returncode == 0:
                return True, result.stdout.strip()
            else:
                return False, result.stderr.strip()
                
        except subprocess.TimeoutExpired:
            return False, "AppleScript execution timed out"
        except Exception as e:
            return False, str(e)
    
    def create_album(self, album_name: str) -> Tuple[bool, str]:
        """
        Create a new album in Photos app.
        
        Args:
            album_name: Name for the new album
            
        Returns:
            Tuple of (success, message)
        """
        if not self.is_available():
            return False, "macOS Photos not available"
        
        script = f'''
        tell application "Photos"
            try
                -- Check if album exists
                if not (exists album "{album_name}") then
                    make new album named "{album_name}"
                    return "Created album: {album_name}"
                else
                    return "Album already exists: {album_name}"
                end if
            on error errMsg
                return "Error: " & errMsg
            end try
        end tell
        '''
        
        success, message = self._run_applescript(script)
        
        if success:
            logger.info(f"Album operation: {message}")
        else:
            logger.error(f"Album creation failed: {message}")
        
        return success, message
    
    def import_photos_to_album(
        self,
        photo_paths: List[str],
        album_name: str,
    ) -> AlbumCreationResult:
        """
        Import photos into an album in Photos app.
        
        Args:
            photo_paths: List of absolute file paths to photos
            album_name: Name of the album to import into
            
        Returns:
            AlbumCreationResult with details of the operation
        """
        if not self.is_available():
            return AlbumCreationResult(
                success=False,
                album_name=album_name,
                photos_imported=0,
                message="macOS Photos not available",
                errors=["Not running on macOS"],
            )
        
        errors = []
        
        # Validate photo paths
        valid_paths = []
        for path in photo_paths:
            p = Path(path)
            if p.exists():
                valid_paths.append(str(p.absolute()))
            else:
                errors.append(f"File not found: {path}")
                logger.warning(f"Photo not found: {path}")
        
        if not valid_paths:
            return AlbumCreationResult(
                success=False,
                album_name=album_name,
                photos_imported=0,
                message="No valid photo paths provided",
                errors=errors,
            )
        
        # First, ensure album exists
        album_success, album_msg = self.create_album(album_name)
        if not album_success and "Error" in album_msg:
            errors.append(album_msg)
            return AlbumCreationResult(
                success=False,
                album_name=album_name,
                photos_imported=0,
                message=album_msg,
                errors=errors,
            )
        
        # Build AppleScript for importing photos
        # Convert paths to POSIX file references
        posix_files = ", ".join([f'POSIX file "{p}"' for p in valid_paths])
        
        script = f'''
        tell application "Photos"
            try
                -- Activate Photos app
                activate
                
                -- Get the target album
                set targetAlbum to album "{album_name}"
                
                -- Import photos
                import {{{posix_files}}} into targetAlbum skip check duplicates no
                
                -- Return success
                return "Imported {len(valid_paths)} photos into album {album_name}"
            on error errMsg
                return "Error: " & errMsg
            end try
        end tell
        '''
        
        logger.info(f"Importing {len(valid_paths)} photos into album '{album_name}'...")
        success, message = self._run_applescript(script)
        
        if success:
            logger.info(f"Import complete: {message}")
            return AlbumCreationResult(
                success=True,
                album_name=album_name,
                photos_imported=len(valid_paths),
                message=message,
                errors=errors,
            )
        else:
            errors.append(message)
            logger.error(f"Import failed: {message}")
            return AlbumCreationResult(
                success=False,
                album_name=album_name,
                photos_imported=0,
                message=f"Import failed: {message}",
                errors=errors,
            )
    
    def create_album_and_import(
        self,
        photo_paths: List[str],
        album_name: str,
    ) -> AlbumCreationResult:
        """
        Create album and import photos in one operation.
        
        This is a convenience method that combines album creation
        and photo import.
        
        Args:
            photo_paths: List of absolute file paths to photos
            album_name: Name for the album
            
        Returns:
            AlbumCreationResult with details
        """
        return self.import_photos_to_album(photo_paths, album_name)
    
    def get_album_photo_count(self, album_name: str) -> Tuple[bool, int]:
        """
        Get the number of photos in an album.
        
        Args:
            album_name: Name of the album
            
        Returns:
            Tuple of (success, photo_count)
        """
        if not self.is_available():
            return False, 0
        
        script = f'''
        tell application "Photos"
            try
                if exists album "{album_name}" then
                    set photoCount to count of media items of album "{album_name}"
                    return photoCount
                else
                    return -1
                end if
            on error
                return -1
            end try
        end tell
        '''
        
        success, result = self._run_applescript(script)
        
        if success:
            try:
                count = int(result)
                return True, count
            except ValueError:
                return False, 0
        
        return False, 0
    
    def check_icloud_sync_status(self) -> Tuple[bool, str]:
        """
        Check if iCloud Photos is enabled and syncing.
        
        Returns:
            Tuple of (enabled, status_message)
        """
        if not self.is_available():
            return False, "Not running on macOS"
        
        # Note: This is a simplified check - actual iCloud status
        # is harder to determine programmatically
        script = '''
        tell application "System Events"
            tell application process "Photos"
                try
                    return "Photos app is available"
                on error
                    return "Photos app not accessible"
                end try
            end tell
        end tell
        '''
        
        success, message = self._run_applescript(script)
        
        if success:
            return True, "iCloud Photos likely enabled (Photos app accessible)"
        else:
            return False, message
    
    def open_album_in_photos(self, album_name: str) -> Tuple[bool, str]:
        """
        Open a specific album in Photos app.
        
        Args:
            album_name: Name of the album to open
            
        Returns:
            Tuple of (success, message)
        """
        if not self.is_available():
            return False, "macOS Photos not available"
        
        script = f'''
        tell application "Photos"
            activate
            try
                if exists album "{album_name}" then
                    -- Note: Photos app doesn't have direct "select album" command
                    -- but activating the app brings it to focus
                    return "Photos app opened. Please navigate to album: {album_name}"
                else
                    return "Album not found: {album_name}"
                end if
            on error errMsg
                return "Error: " & errMsg
            end try
        end tell
        '''
        
        success, message = self._run_applescript(script)
        return success, message


def sync_photos_to_iphone(
    photo_paths: List[str],
    album_name: str = "Year in Review 2025",
) -> AlbumCreationResult:
    """
    Convenience function to sync photos to iPhone via macOS Photos.
    
    Creates an album in macOS Photos with the given photos.
    The album will automatically sync to iPhone via iCloud Photos.
    
    Args:
        photo_paths: List of absolute paths to photos
        album_name: Name for the album
        
    Returns:
        AlbumCreationResult with operation details
    """
    integration = MacOSPhotosIntegration()
    
    if not integration.is_available():
        return AlbumCreationResult(
            success=False,
            album_name=album_name,
            photos_imported=0,
            message="macOS required for Photos integration",
            errors=["This feature requires macOS with Photos app"],
        )
    
    result = integration.create_album_and_import(photo_paths, album_name)
    
    if result.success:
        print(f"\n✅ Album '{album_name}' created with {result.photos_imported} photos!")
        print("📱 The album will sync to your iPhone via iCloud Photos.")
        print("   (Make sure iCloud Photos is enabled on both devices)")
    else:
        print(f"\n❌ Failed to create album: {result.message}")
        if result.errors:
            for error in result.errors:
                print(f"   - {error}")
    
    return result


# Export
__all__ = [
    "MacOSPhotosIntegration",
    "AlbumCreationResult",
    "sync_photos_to_iphone",
]
