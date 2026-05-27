import json
import os
import shutil
from pathlib import Path
from rich.console import Console

console = Console()

CONFIG_DIR = Path.home() / ".config" / "linseed"
LLM_CONFIG_FILE = CONFIG_DIR / "llm_config.json"
LLM_PROVIDERS_FILE = CONFIG_DIR / "llm_providers.json"

# The default providers catalog shipped with linseed
_BUNDLED_PROVIDERS = Path(__file__).parent / "llm_providers.json"


def _ensure_config_dir() -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)

    # Copy bundled providers catalog if not already there
    # User can edit it freely after this
    if not LLM_PROVIDERS_FILE.exists() and _BUNDLED_PROVIDERS.exists():
        shutil.copy(_BUNDLED_PROVIDERS, LLM_PROVIDERS_FILE)


def get_providers() -> dict:
    _ensure_config_dir()
    if LLM_PROVIDERS_FILE.exists():
        with open(LLM_PROVIDERS_FILE) as f:
            return json.load(f)
    return {}


def get_llm_config() -> dict:
    if not LLM_CONFIG_FILE.exists():
        return {}
    with open(LLM_CONFIG_FILE) as f:
        return json.load(f)


def save_llm_config(config: dict) -> None:
    _ensure_config_dir()
    with open(LLM_CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)


# Keep get_config/save_config as aliases so existing code doesn't break
def get_config() -> dict:
    return get_llm_config()


def save_config(config: dict) -> None:
    save_llm_config(config)


def get_api_key(provider: str) -> str | None:
    providers = get_providers()
    env_var = providers.get(provider, {}).get("env_var", "")
    if env_var and os.environ.get(env_var):
        return os.environ[env_var]
    config = get_llm_config()
    return config.get("api_keys", {}).get(provider)


def ensure_api_key(provider: str) -> str:
    # Ollama and any future local providers need no key
    providers = get_providers()
    if not providers.get(provider, {}).get("env_var", ""):
        return None
    
    key = get_api_key(provider)
    if key:
        return key

    providers = get_providers()
    info = providers.get(provider, {})
    name = info.get("name", provider)
    url = info.get("api_key_url", "")

    console.print(f"\n[yellow]No {name} API key found.[/yellow]")
    console.print(f"[dim]Get one at: {url}[/dim]")
    console.print(f"[dim]Saved to {LLM_CONFIG_FILE} — never inside your project.[/dim]\n")

    key = input(f"Paste your {name} API key: ").strip()
    if not key:
        console.print("[red]No key entered. Exiting.[/red]")
        raise SystemExit(1)

    config = get_llm_config()
    config.setdefault("api_keys", {})[provider] = key
    save_llm_config(config)

    console.print(f"[green]✓ API key saved.[/green]\n")
    return key