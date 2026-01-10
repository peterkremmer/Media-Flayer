# QUICK ACTION: Implement Settings Security

## What's Done ✅
- Removed personal path from `config/settings.json`
- Created `src/config_manager.py` (handles settings from home directory)
- Created `src/setup_helper.py` (interactive setup)
- `.gitignore` already correct

## What You Need to Do (15 minutes)

### Step 1: Update `src/gui/main_window.py`

**Find line ~73** (the `_load_settings` method):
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

---

**Find line ~83** (the `_save_settings` method):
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

### Step 2: Test It

```bash
# Open PowerShell in your project directory

# Option A: Run directly
python launch.py

# Option B: Run with script
.\run.bat
```

**Check:**
- App launches normally
- Settings are created in:
  - **Windows**: `C:\Users\YourName\AppData\Local\Media-Flayer\settings.json`
  - **Mac/Linux**: `~/.config/media-flayer/settings.json`

---

### Step 3: Verify Git Status

```bash
git status
```

**Should show:**
- ✅ Nothing related to `config/settings.json`
- ✅ Nothing showing personal data

**Should NOT show:**
- ❌ `config/settings.json` modified
- ❌ Any paths or usernames

---

### Step 4: You're Done! 🎉

Now you can safely:
```bash
git add .
git commit -m "Move settings to user home directory for security"
git push origin main
```

---

## Verification Checklist

Before pushing to GitHub, verify:

- [ ] Settings load on app startup (no errors)
- [ ] Settings are created in home directory, not project folder
- [ ] You can modify settings and they persist
- [ ] `git status` shows no `.json` files with personal data
- [ ] `config/settings.json` is NOT in `git status` output
- [ ] Only `config/settings.example.json` exists in the repo (the template)

---

## If Something Goes Wrong

### "ConfigManager not found" error
**Fix:** Make sure import is:
```python
from config_manager import ConfigManager
```
(not `from src.config_manager`)

### Settings not saving
**Check:** Is the user's config directory writable?
- Windows: `C:\Users\YourName\AppData\Local\Media-Flayer\`
- Mac/Linux: `~/.config/media-flayer/`

### Old settings.json in project still being used
**Fix:** Delete it manually:
```bash
rm config/settings.json
```
Then restart the app.

---

## Summary: The Path Forward

**Before (Risky):**
```
You: config/settings.json (with personal data)
     ↓
     git push
     ↓
GitHub: Your username, folder paths exposed
```

**After (Safe):**
```
You: ~/.config/media-flayer/settings.json (local, never pushed)
     ↓
     git push
     ↓
GitHub: Only config/settings.example.json (template, no personal data) ✅
```

---

## Files Reference

| File | Purpose | Action |
|------|---------|--------|
| `src/config_manager.py` | Handles loading/saving | Keep as-is ✓ |
| `src/setup_helper.py` | Interactive setup | Keep as-is ✓ |
| `config/settings.json` | Your local settings | Ignored by Git ✓ |
| `config/settings.example.json` | Template for users | In repo ✓ |
| `docs/SETTINGS_CONFIGURATION.md` | Full documentation | Reference ✓ |
| `OPTIONS_GUIDE.md` | Comparison of approaches | Reference ✓ |

---

## One More Thing: .gitignore Double-Check

Your `.gitignore` already has this (good!):
```
config/settings.json
config/settings.local.json
```

So even if you accidentally left `config/settings.json` with personal data, Git won't commit it.

But now with **home directory storage**, it's IMPOSSIBLE to even accidentally commit personal data! 🔐

---

**Ready? Let's make your first GitHub upload secure and professional!** 🚀

