"""First-run setup helper for Media-Flayer.

This script helps users configure their settings interactively
on first run, storing them in their home directory.
"""
import json
import logging
from pathlib import Path
from src.config_manager import ConfigManager

logger = logging.getLogger(__name__)


def configure_settings_interactive() -> dict:
    """Interactively configure settings for first run.
    
    Returns:
        dict: User-configured settings
    """
    settings = ConfigManager.load_settings()
    
    print("\n" + "="*60)
    print("Media-Flayer - First Run Setup")
    print("="*60)
    
    # LLM Configuration
    print("\n[LLM Configuration]")
    provider = input("LLM Provider (ollama/anythingllm) [ollama]: ").strip() or "ollama"
    settings["llm"]["provider"] = provider
    
    if provider == "ollama":
        base_url = input(f"Ollama Base URL [{settings['llm']['ollama']['base_url']}]: ").strip()
        if base_url:
            settings["llm"]["ollama"]["base_url"] = base_url
        
        text_model = input(f"Text Model [{settings['llm']['ollama']['text_model']}]: ").strip()
        if text_model:
            settings["llm"]["ollama"]["text_model"] = text_model
        
        vision_model = input(f"Vision Model [{settings['llm']['ollama']['vision_model']}]: ").strip()
        if vision_model:
            settings["llm"]["ollama"]["vision_model"] = vision_model
    
    elif provider == "anythingllm":
        base_url = input(f"AnythingLLM Base URL [{settings['llm']['anythingllm']['base_url']}]: ").strip()
        if base_url:
            settings["llm"]["anythingllm"]["base_url"] = base_url
        
        api_key = input("AnythingLLM API Key [leave blank to set later]: ").strip()
        if api_key:
            settings["llm"]["anythingllm"]["api_key"] = api_key
    
    # Export Configuration
    print("\n[Export Configuration]")
    obsidian_vault = input("Obsidian Vault Path (leave blank to skip) []: ").strip()
    if obsidian_vault:
        settings["export"]["obsidian_vault"] = obsidian_vault
    
    # Save settings
    ConfigManager.save_settings(settings)
    config_path = ConfigManager.get_settings_path()
    print(f"\n✓ Settings saved to: {config_path}")
    print("\nYou can edit this file at any time to change settings.")
    
    return settings
