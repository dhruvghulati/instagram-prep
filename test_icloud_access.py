#!/usr/bin/env python3
"""
Test script to verify iCloud Photos access via the web API.

This script demonstrates cross-platform iCloud photo access that works
from any device (not just macOS), making it suitable for eventual
conversion to an iPhone app.

Usage:
    python test_icloud_access.py

You'll be prompted for:
    - Apple ID email
    - Password (or app-specific password)
    - 2FA code (if enabled)
"""

import os
import sys
from datetime import datetime, timedelta
from getpass import getpass


def test_icloud_connection():
    """Test connection to iCloud Photos."""
    try:
        from pyicloud import PyiCloudService
    except ImportError:
        print("Error: pyicloud not installed. Run: pip install pyicloud")
        return False

    print("=" * 60)
    print("iCloud Photos Access Test")
    print("=" * 60)
    print()

    # Get credentials
    apple_id = input("Enter your Apple ID (email): ").strip()
    if not apple_id:
        print("Error: Apple ID required")
        return False

    password = getpass("Enter your password (or app-specific password): ")
    if not password:
        print("Error: Password required")
        return False

    print()
    print("Connecting to iCloud...")

    try:
        # Initialize iCloud connection
        api = PyiCloudService(apple_id, password)

        # Handle 2FA if required
        if api.requires_2fa:
            print()
            print("Two-factor authentication required.")
            code = input("Enter the 2FA code sent to your devices: ").strip()

            result = api.validate_2fa_code(code)
            if not result:
                print("Error: Invalid 2FA code")
                return False

            print("2FA validation successful!")

            # Trust this session
            if not api.is_trusted_session:
                print("Trusting this session...")
                api.trust_session()

        elif api.requires_2sa:
            # Older 2-step verification
            print()
            print("Two-step verification required.")
            devices = api.trusted_devices

            for i, device in enumerate(devices):
                name = device.get('deviceName', f'Device {i+1}')
                print(f"  {i+1}. {name}")

            device_idx = int(input("Select device number: ")) - 1
            device = devices[device_idx]

            if not api.send_verification_code(device):
                print("Error: Failed to send verification code")
                return False

            code = input("Enter the verification code: ").strip()
            if not api.validate_verification_code(device, code):
                print("Error: Invalid verification code")
                return False

        print()
        print("✓ Successfully connected to iCloud!")
        print()

        # Test photo access
        print("Testing Photos access...")

        if not hasattr(api, 'photos') or api.photos is None:
            print("Error: Photos service not available")
            return False

        photos = api.photos

        # Get album info
        print()
        print("Available Albums:")
        print("-" * 40)

        albums = list(photos.albums.keys())
        for album_name in albums[:10]:  # Show first 10 albums
            album = photos.albums[album_name]
            try:
                # Some albums may not have a direct count
                print(f"  • {album_name}")
            except Exception:
                print(f"  • {album_name}")

        if len(albums) > 10:
            print(f"  ... and {len(albums) - 10} more albums")

        # Get recent photos
        print()
        print("Recent Photos (last 5):")
        print("-" * 40)

        all_photos = photos.all
        recent_photos = []

        for i, photo in enumerate(all_photos):
            if i >= 5:
                break
            recent_photos.append(photo)

            # Extract metadata
            filename = photo.filename
            created = photo.created
            dimensions = f"{photo.dimensions[0]}x{photo.dimensions[1]}" if photo.dimensions else "unknown"

            print(f"  {i+1}. {filename}")
            print(f"     Date: {created}")
            print(f"     Size: {dimensions}")
            print()

        # Summary
        print("=" * 60)
        print("Summary")
        print("=" * 60)
        print(f"  Albums found: {len(albums)}")
        print(f"  Connection: Successful")
        print()
        print("✓ iCloud Photos access is working!")
        print()
        print("You can now use this connection to:")
        print("  • Fetch photos from any device")
        print("  • Access photos for the year-in-review agent")
        print("  • Build a cross-platform photo app")

        return True

    except Exception as e:
        print(f"Error connecting to iCloud: {e}")
        import traceback
        traceback.print_exc()
        return False


def show_photo_details(api, count=10):
    """Show detailed info about recent photos."""
    print()
    print(f"Fetching details for {count} recent photos...")
    print("-" * 60)

    photos = api.photos.all

    for i, photo in enumerate(photos):
        if i >= count:
            break

        print(f"\nPhoto {i+1}:")
        print(f"  Filename: {photo.filename}")
        print(f"  Created: {photo.created}")
        print(f"  Dimensions: {photo.dimensions}")
        print(f"  Asset date: {photo.asset_date}")

        # Location if available
        location = photo.location
        if location:
            print(f"  Location: {location}")


if __name__ == "__main__":
    success = test_icloud_connection()
    sys.exit(0 if success else 1)
