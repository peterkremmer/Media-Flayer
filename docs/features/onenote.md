# OneNote Export Feature

## Overview
Media-Flayer now supports exporting video summaries and transcripts directly to Microsoft OneNote. The feature works in two modes:

### Mode 1: HTML Export (No API Required)
- Automatically saves exported content as HTML files
- Files are stored in `~/.config/media-flayer/onenote_exports/`
- Users can manually import the HTML into OneNote
- **No setup required** - works immediately

### Mode 2: Automated Sync (With API Token)
- Directly creates pages in your OneNote notebook
- Requires Microsoft Graph API authentication
- Automatically creates notebook and section if they don't exist
- One-click export with automatic sync

## Configuration

### Settings Dialog - Export Tab

The OneNote section in the Export settings tab includes:

1. **Notebook Name** (default: "Media-Flayer")
   - Name of the OneNote notebook to export to
   - Created automatically if it doesn't exist

2. **Section Name** (default: "Videos")
   - Name of the section within the notebook
   - Created automatically if it doesn't exist

3. **API Token** (optional, for automatic sync)
   - Microsoft Graph API token for automatic uploads
   - Leave empty to use HTML export mode
   - Stored securely in user's home directory config

### Getting an API Token

To enable automatic OneNote sync:

1. Visit [Microsoft Developer Portal](https://dev.microsoft.com/)
2. Create a new app registration
3. Generate an OAuth token with permissions:
   - `onenote.readwrite`
   - `onenote.readwrite.all`
4. Paste the token in Settings → Export → OneNote API Token
5. Future exports will sync automatically

## Export Content Options

When exporting to OneNote, the following content types can be included (configured in Export tab):

- ✓ **Full Transcript** - Complete transcript with timestamps
- ✓ **AI Summary** - The AI-generated summary
- ✓ **Generated Article** - Full article with sections
- ✓ **Screenshots** - Images from the video and transcript
- ✓ **Key Moments** - Timestamps of important moments
- ✓ **Video Metadata** - Title, channel, duration, publish date

Each option can be toggled independently in the "Export Content" section.

## Usage

### Export Button
In the main window, after processing a video:
1. Click the **"OneNote"** button in the action buttons
2. Content is exported to OneNote (or saved as HTML if no API token)
3. Status bar shows success/failure

### Without API Token
- HTML file is saved locally
- User gets a notification with the file path
- Can be imported manually into OneNote via:
  1. Open OneNote
  2. Click Import → HTML File
  3. Select the file from `~/.config/media-flayer/onenote_exports/`

### With API Token
- Video automatically appears in configured OneNote notebook/section
- No manual steps required
- Status bar shows immediate confirmation

## Implementation Details

### OneNoteExporter Class
Located in `src/core/export_onenote.py`

**Key Methods:**
- `export_video()` - Main export method
- `_build_page_html()` - Creates HTML content with proper structure
- `_push_to_onenote()` - Syncs with OneNote API (if token available)
- `_get_or_create_notebook()` - Ensures notebook exists
- `_get_or_create_section()` - Ensures section exists
- `_save_as_html()` - Fallback HTML export

**Features:**
- Automatic HTML escaping for special characters
- Markdown to HTML conversion for content
- Image handling and embedding
- Graceful fallback if API fails
- Comprehensive error logging

### GUI Integration

**Main Window (`src/gui/main_window.py`):**
- Added "OneNote" button next to Obsidian button
- Button enabled when video is processed
- Export method: `_on_export_onenote()`
- Handles both API and HTML modes transparently

**Settings Dialog (`src/gui/settings_dialog.py`):**
- OneNote configuration in Export tab
- Fields: notebook name, section name, API token
- Loads/saves settings properly
- Help text with Microsoft developer portal link

### Settings Structure
```json
{
  "export": {
    "onenote": {
      "notebook_name": "Media-Flayer",
      "section_name": "Videos",
      "api_token": ""
    }
  }
}
```

## HTML Export Format

When exporting without API token, HTML includes:

```html
<?xml version="1.0" encoding="utf-8"?>
<html xmlns="http://www.w3.org/1999/xhtml">
<head>
  <title>Video Title</title>
</head>
<body>
  <h1>Video Title</h1>
  <p><strong>Video:</strong> <a href="...">Watch on YouTube</a></p>
  <p><strong>Duration:</strong> HH:MM:SS</p>
  <p><strong>Channel:</strong> Channel Name</p>
  <p><strong>Published:</strong> Date</p>
  
  <h2>Summary</h2>
  <!-- Summary content -->
  
  <h2>Article</h2>
  <!-- Article sections with screenshots -->
  
  <h2>Transcript</h2>
  <!-- Transcript sections with timestamps -->
</body>
</html>
```

## Error Handling

The exporter handles various error scenarios:

1. **API Token Invalid** - Falls back to HTML export automatically
2. **Network Error** - Shows error message, doesn't crash
3. **Notebook/Section Not Found** - Creates them automatically
4. **Invalid Content** - Sanitizes special characters, escapes HTML
5. **Missing Fields** - Uses sensible defaults

## File Storage

- **Configuration**: `~/.config/media-flayer/settings.json`
- **HTML Exports**: `~/.config/media-flayer/onenote_exports/`
- **Format**: `{VideoTitle}_{Timestamp}.html`
- **Timestamp**: `YYYYMMDD_HHMMSS`

## API Endpoint
- **Base**: `https://graph.microsoft.com/v1.0`
- **Notebooks**: `/me/onenote/notebooks`
- **Sections**: `/me/onenote/notebooks/{id}/sections`
- **Pages**: `/me/onenote/sections/{id}/pages`

## Dependencies
- **Optional**: `requests` library (for API mode)
- **Built-in**: `json`, `re`, `pathlib`, `datetime`

## Notes

- Without API token, exports are completely local - no internet required
- HTML exports can be imported at any time, no rush
- OneNote API requires valid Microsoft authentication
- Notebook and section names are case-sensitive
- Token is stored unencrypted in settings file (consider location security)

## Future Enhancements

Potential improvements:
- Support for OneDrive document library
- Automatic image upload to OneDrive with embedded links
- Batch export of multiple videos
- OneNote template selection
- Custom HTML templates
- Direct video link embedding
