# Settings Configuration - Implementation Guide

## The Problem
Your `config/settings.json` currently contains personal information (Windows username, OneDrive paths) that could be accidentally committed to GitHub.

## The Solution
**Move settings to the user's home directory** instead of keeping them in the project folder.

---

## Implementation Steps

### Step 1: Verify .gitignore (Already Done ✓)
Your `.gitignore` already excludes:
```
config/settings.json
config/settings.local.json
```

But the file is in the project directory, which is risky.

### Step 2: Use the New ConfigManager (NEW)
We've created `src/config_manager.py` that:
- Stores settings in the user's home directory automatically
- Creates settings from `settings.example.json` on first run
- Never requires settings.json in the project folder

**Location of settings:**
- **Windows**: `C:\Users\YourName\AppData\Local\Media-Flayer\settings.json`
- **macOS**: `~/.config/media-flayer/settings.json`
- **Linux**: `~/.config/media-flayer/settings.json`

### Step 3: Update Your Code to Use ConfigManager

#### In `src/gui/main_window.py`, replace the `_load_settings` method:

**Find this:**
```python
def _load_settings(self) -> dict:
    """Load settings from config file."""
    settings_file = self.config_dir / "settings.json"
    if settings_file.exists():
        with open(settings_file, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}
```

**Replace with:**
```python
def _load_settings(self) -> dict:
    """Load settings from user's home directory."""
    from config_manager import ConfigManager
    return ConfigManager.load_settings()
```

**And update `_save_settings` method:**

**Find this:**
```python
def _save_settings(self):
    """Save settings to config file."""
    settings_file = self.config_dir / "settings.json"
    with open(settings_file, "w", encoding="utf-8") as f:
        json.dump(self.settings, f, indent=2)
```

**Replace with:**
```python
def _save_settings(self):
    """Save settings to user's home directory."""
    from config_manager import ConfigManager
    ConfigManager.save_settings(self.settings)
```

---

## Files You Now Have

### 1. `src/config_manager.py` ✓
**Purpose:** Handles all configuration loading/saving
- Automatically creates config directory in user's home
- Creates settings from example on first run
- Logs where settings are stored

### 2. `src/setup_helper.py` ✓
**Purpose:** Interactive first-run configuration
- Guides users through settings setup
- Can be called from main UI on first run

### 3. `config/settings.example.json` ✓
**Purpose:** Template for new installations
- Always stays in the repo (no personal info)
- Copied to user's home on first run

### 4. `config/settings.json` 
**Action:** Delete the personal one and keep a clean one for development
- Keep it in `.gitignore` (already done)
- Developers create their own locally

---

## Testing Your Changes

### Test 1: Fresh Installation
```bash
# Remove old settings
rm config/settings.json

# Run the app
python launch.py
```

**Expected:** Settings are created in `~/.config/media-flayer/` (or AppData on Windows)

### Test 2: Verify No Personal Data
```bash
# Check git status
git status

# Should NOT show config/settings.json
# If it does, remove it:
git rm --cached config/settings.json
git commit -m "Remove settings.json from tracking"
```

### Test 3: Verify Path Independence
```bash
# Move to different directory
cd /some/other/path
python /path/to/media-flayer/launch.py

# Should still load settings from home directory
```

---

## For GitHub Users (After Upload)

When users clone your repo:
1. They run `setup.bat` or `setup.sh`
2. First time they launch the app, `settings.example.json` is copied to `~/.config/media-flayer/settings.json`
3. They can customize their settings
4. Their personal settings are NEVER committed to GitHub

---

## Benefits of This Approach

✅ **Security**: Personal data never in the repo  
✅ **Simplicity**: Users don't need to copy files manually  
✅ **Persistence**: Settings survive git updates  
✅ **Multi-user**: Each user has their own settings  
✅ **Portability**: Works across clones and reinstalls  
✅ **Standard**: Follows OS conventions for app data  

---

## Current State

| Item | Status |
|------|--------|
| `config/settings.json` (current) | ✓ Cleaned of personal data |
| `config/settings.example.json` | ✓ Already exists |
| `src/config_manager.py` | ✓ Created |
| `src/setup_helper.py` | ✓ Created |
| `.gitignore` | ✓ Already correct |
| Update `main_window.py` | ⏳ Next step (see above) |

---

## Quick Reference: Where Settings Go Now

**Before (Risky):**
```
media-flayer/
  config/
    settings.json  ← In repo (might accidentally commit personal data)
```

**After (Safe):**
```
media-flayer/
  config/
    settings.example.json  ← In repo (template only, no personal data)

C:\Users\YourName\AppData\Local\Media-Flayer\
  settings.json  ← User's local copy (never in repo)
```

---

## TL;DR - What You Need to Do

1. ✅ I cleaned `config/settings.json` (removed your personal path)
2. ✅ I created `src/config_manager.py` (handles settings from home dir)
3. ✅ I created `src/setup_helper.py` (interactive setup)
4. ⏳ Update `src/gui/main_window.py` to use ConfigManager (see code above)
5. ⏳ Test it works
6. ⏳ Upload to GitHub with confidence!

