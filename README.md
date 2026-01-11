# Instagram Year-in-Review Photo Agent

An intelligent agent that analyzes your photo library from the past year, identifies key events, selects representative photos, and creates an Instagram-ready album with auto-generated captions.

## Features

- **Photo Analysis**: Connects to Google Photos or iCloud Photos via MCP servers
- **Event Detection**: Clusters photos into distinct events using time gaps and location data
- **Smart Selection**: Picks one representative photo per event
- **Timeline Generation**: Creates natural language timeline of your year
- **Instagram Caption**: Generates engaging post text with hashtags
- **iPhone Ready**: Creates album in macOS Photos that syncs to iPhone via iCloud

## Prerequisites

- macOS with Photos app (for iCloud Photos access)
- Python 3.10+
- [uv](https://docs.astral.sh/uv/) package manager (for MCP servers)
- iCloud Photos enabled (for iPhone sync)

## Installation

1. **Clone the repository**:
   ```bash
   cd /path/to/instagram-prep
   ```

2. **Create virtual environment**:
   ```bash
   python -m venv venv
   source venv/bin/activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment**:
   ```bash
   cp .env.example .env
   # Edit .env with your settings
   ```

5. **Set up MCP servers** (see MCP Setup section below)

## MCP Setup

### Smart Photo Journal MCP (iCloud Photos)

```bash
# Clone the MCP server
cd external_mcp_servers
git clone https://github.com/siddhant-k-code/memory-journal-mcp-server.git
cd memory-journal-mcp-server
uv sync
```

### Google Services MCP (Google Photos)

```bash
# Clone the MCP server
cd external_mcp_servers
git clone https://github.com/cloudboostup/mcp-google-services.git
cd mcp-google-services
pip install -r requirements.txt
```

### Configure Cursor MCP

Add to your `.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "smart-photo-journal": {
      "command": "uv",
      "args": [
        "--directory",
        "/path/to/external_mcp_servers/memory-journal-mcp-server",
        "run",
        "server.py"
      ]
    }
  }
}
```

## Usage

```bash
# Run the agent
python main.py

# With options
python main.py --year 2025 --max-events 12 --album-name "My Year 2025"
```

## Output

After running, you'll find:

- `output/instagram_post.txt` - Ready-to-use Instagram caption
- `output/selected_photos.json` - Metadata of selected photos
- `output/timeline_summary.md` - Full timeline document
- Album created in macOS Photos (syncs to iPhone)

## Architecture

```
Photos Source (Google Photos / iCloud)
         │
         ▼
    MCP Servers (Smart Photo Journal / Google Services)
         │
         ▼
    Event Detection (time-gap clustering)
         │
         ▼
    Photo Selection (1 per event)
         │
         ▼
    Timeline & Caption Generation
         │
         ▼
    macOS Photos Album → iCloud Sync → iPhone
         │
         ▼
    Ready for Instagram!
```

## Project Structure

```
instagram-prep/
├── config/                    # Configuration files
├── src/
│   ├── mcp_integrations/      # MCP client wrappers
│   ├── event_detector.py      # Event clustering
│   ├── photo_selector.py      # Photo selection
│   ├── timeline_generator.py  # Timeline creation
│   ├── instagram_generator.py # Caption generation
│   └── output_manager.py      # Output handling
├── external_mcp_servers/      # Cloned MCP repos
├── output/                    # Generated files
├── main.py                    # Entry point
└── requirements.txt
```

## License

MIT
