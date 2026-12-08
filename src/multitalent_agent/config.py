from __future__ import annotations

import json
import os
import stat
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, Optional

APP_DIR = Path(os.environ.get("MTA_HOME", str(Path.home() / ".multitalent")))
CONFIG_PATH = Path(os.environ.get("MTA_CONFIG", str(APP_DIR / "config.json")))

PRESETS: Dict[str, Dict[str, str]] = {
    "openai": {
        "label": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "key_env": "OPENAI_API_KEY",
    },
    "gemini": {
        "label": "Google Gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "model": "gemini-2.0-flash",
        "key_env": "GEMINI_API_KEY",
    },
    "openrouter": {
        "label": "OpenRouter",
        "base_url": "https://openrouter.ai/api/v1",
        "model": "openai/gpt-4o-mini",
        "key_env": "OPENROUTER_API_KEY",
    },
    "groq": {
        "label": "Groq",
        "base_url": "https://api.groq.com/openai/v1",
        "model": "llama-3.3-70b-versatile",
        "key_env": "GROQ_API_KEY",
    },
    "deepseek": {
        "label": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
        "key_env": "DEEPSEEK_API_KEY",
    },
    "mistral": {
        "label": "Mistral AI",
        "base_url": "https://api.mistral.ai/v1",
        "model": "mistral-large-latest",
        "key_env": "MISTRAL_API_KEY",
    },
    "ollama": {
        "label": "Ollama (lokal, offline)",
        "base_url": "http://localhost:11434/v1",
        "model": "llama3.1",
        "key_env": "",
    },
    "lmstudio": {
        "label": "LM Studio (lokal)",
        "base_url": "http://localhost:1234/v1",
        "model": "local-model",
        "key_env": "",
    },
    "custom": {
        "label": "OpenAI-compatible lainnya",
        "base_url": "",
        "model": "",
        "key_env": "",
    },
}


def provider_names() -> list:
    return [
        "openai",
        "gemini",
        "openrouter",
        "groq",
        "deepseek",
        "mistral",
        "ollama",
        "lmstudio",
        "custom",
    ]


def set_provider(config: "Config", provider: str) -> None:
    preset = PRESETS[provider]
    if provider != config.provider:
        config.api_key = ""
    config.provider = provider
    config.base_url = preset["base_url"]
    config.model = preset["model"]


def _default_workspace() -> Path:
    return Path.home() / "MTA-Workspace"


@dataclass
class Config:
    provider: str = "openai"
    model: str = ""
    base_url: str = ""
    api_key: str = ""
    temperature: float = 0.3
    max_steps: int = 16
    workspace: str = ""
    auto_approve: bool = False
    talent: str = "general"
    allow_local_fetch: bool = False
    stream: bool = True
    verbose: bool = False
    tavily_api_key: str = ""
    extra: Dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.apply_preset()
        if not self.workspace:
            self.workspace = str(_default_workspace())
        if not self.tavily_api_key:
            self.tavily_api_key = os.environ.get("TAVILY_API_KEY", "")

    def apply_preset(self) -> None:
        preset = PRESETS.get(self.provider, PRESETS["custom"])
        if not self.base_url:
            self.base_url = preset["base_url"]
        if not self.model:
            self.model = preset["model"]

    @property
    def workspace_path(self) -> Path:
        return Path(self.workspace).expanduser().resolve()

    def ensure_workspace(self) -> Path:
        path = self.workspace_path
        path.mkdir(parents=True, exist_ok=True)
        return path

    def key_env_name(self) -> str:
        return PRESETS.get(self.provider, PRESETS["custom"]).get("key_env", "")

    def resolved_api_key(self) -> str:
        if self.api_key:
            return self.api_key
        env_name = self.key_env_name()
        if env_name and os.environ.get(env_name):
            return os.environ[env_name]
        for fallback in ("MTA_API_KEY", "OPENAI_API_KEY"):
            if os.environ.get(fallback):
                return os.environ[fallback]
        return ""

    def masked_key(self) -> str:
        key = self.resolved_api_key()
        if not key:
            return "(belum diset)"
        if len(key) <= 8:
            return "*" * len(key)
        return key[:4] + "*" * (len(key) - 8) + key[-4:]

    def validate(self) -> Optional[str]:
        if not self.base_url:
            return "base_url kosong. Jalankan 'mta setup' atau isi MTA_BASE_URL."
        if not self.model:
            return "model kosong. Jalankan 'mta setup' atau isi MTA_MODEL."
        needs_key = bool(self.key_env_name())
        if needs_key and not self.resolved_api_key():
            env_name = self.key_env_name() or "MTA_API_KEY"
            return (
                "API key belum diset. Jalankan 'mta setup' atau ekspor "
                f"{env_name}."
            )
        return None

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)

    def save(self, path: Optional[Path] = None) -> None:
        path = Path(path) if path else CONFIG_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
        try:
            path.chmod(stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            pass


def _from_file(path: Path) -> Dict[str, object]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Gagal membaca config {path}: {exc}")
    if not isinstance(data, dict):
        raise SystemExit(f"Config {path} harus berupa objek JSON.")
    return data


def load_config(path: Optional[Path] = None) -> Config:
    path = Path(path) if path else CONFIG_PATH
    data = _from_file(path)
    file_provider = str(data.get("provider") or "openai")

    env_map = {
        "MTA_PROVIDER": "provider",
        "MTA_MODEL": "model",
        "MTA_BASE_URL": "base_url",
        "MTA_API_KEY": "api_key",
        "MTA_WORKSPACE": "workspace",
        "MTA_TALENT": "talent",
        "MTA_TEMPERATURE": "temperature",
        "MTA_MAX_STEPS": "max_steps",
        "MTA_STREAM": "stream",
        "MTA_VERBOSE": "verbose",
        "MTA_AUTO_APPROVE": "auto_approve",
        "MTA_ALLOW_LOCAL_FETCH": "allow_local_fetch",
        "TAVILY_API_KEY": "tavily_api_key",
    }
    for env_name, field_name in env_map.items():
        if env_name in os.environ:
            data[field_name] = os.environ[env_name]

    provider = str(data.get("provider") or "openai")
    if "MTA_PROVIDER" in os.environ and provider != file_provider:
        preset = PRESETS.get(provider, PRESETS["custom"])
        if "MTA_BASE_URL" not in os.environ:
            data["base_url"] = preset["base_url"]
        if "MTA_MODEL" not in os.environ:
            data["model"] = preset["model"]
        if "MTA_API_KEY" not in os.environ:
            data["api_key"] = ""

    allowed = {f for f in Config.__dataclass_fields__}  # type: ignore[attr-defined]
    data = {k: v for k, v in data.items() if k in allowed}

    for int_field in ("max_steps",):
        if int_field in data:
            data[int_field] = int(data[int_field])
    for float_field in ("temperature",):
        if float_field in data:
            data[float_field] = float(data[float_field])
    for bool_field in ("auto_approve", "allow_local_fetch", "stream", "verbose"):
        if bool_field in data:
            value = data[bool_field]
            data[bool_field] = value if isinstance(value, bool) else str(value).lower() in {"1", "true", "yes", "on"}

    return Config(**data)  # type: ignore[arg-type]
