from __future__ import annotations

import getpass
import platform
import sys
import tempfile
from pathlib import Path

from .config import CONFIG_PATH, PRESETS, load_config, provider_names, set_provider
from .console import Console
from .llm import LLMClient, LLMError
from .memory import MemoryStore
from .prompts import TALENTS
from .talents import build_registry


def cmd_setup() -> int:
    console = Console()
    config = load_config()
    console.bold("Setup MTA - Multi-Talent Agent")
    console.print("Pilih provider LLM:\n")
    names = provider_names()
    for index, name in enumerate(names, 1):
        preset = PRESETS[name]
        suffix = "  (butuh API key)" if preset["key_env"] else "  (tanpa API key)"
        console.print(f"  {index}. {preset['label']:<28} {name}{suffix}")

    default_index = names.index(config.provider) + 1 if config.provider in names else 1
    raw = input(f"\nNomor provider [{default_index}]: ").strip()
    try:
        provider = names[int(raw) - 1] if raw else config.provider
    except (ValueError, IndexError):
        console.error("Pilihan tidak valid.")
        return 1

    preset = PRESETS[provider]
    set_provider(config, provider)

    if provider == "custom":
        base_url = input("Base URL (OpenAI-compatible, akhiri dengan /v1): ").strip()
        if not base_url:
            console.error("Base URL wajib untuk provider custom.")
            return 1
        config.base_url = base_url
        model = input("Nama model: ").strip()
        if not model:
            console.error("Model wajib untuk provider custom.")
            return 1
        config.model = model

    if preset["key_env"] or provider == "custom":
        hint = f", kosongkan untuk memakai env {preset['key_env']}" if preset["key_env"] else ""
        key = getpass.getpass(f"API key {preset['label']}{hint}: ").strip()
        if key:
            config.api_key = key
    else:
        console.dim("Provider lokal tidak memerlukan API key.")

    model_input = input(f"Model [{config.model}]: ").strip()
    if model_input:
        config.model = model_input
    workspace_default = config.workspace or str(Path.home() / "MTA-Workspace")
    workspace_input = input(f"Folder kerja [{workspace_default}]: ").strip()
    if workspace_input:
        config.workspace = str(Path(workspace_input).expanduser().resolve())
    talent_input = input(f"Talent default [{config.talent}]: ").strip()
    if talent_input and talent_input in TALENTS:
        config.talent = talent_input

    config.save()
    console.success(f"\nKonfigurasi disimpan di {CONFIG_PATH}")
    problem = config.validate()
    if problem:
        console.warn(f"Perhatian: {problem}")
    console.print("\nLangkah berikutnya:")
    console.print("  1. mta doctor                    -> cek koneksi & konfigurasi")
    console.print("  2. mta                           -> mulai mode interaktif")
    console.print('  3. mta "halo, siapa kamu?"       -> sekali jalan')
    return 0


def cmd_doctor() -> int:
    console = Console()
    config = load_config()
    console.bold("MTA Doctor")
    ok = True
    console.print(f"  Python        : {platform.python_version()} ({platform.system()} {platform.machine()})")
    if sys.version_info < (3, 9):
        console.error("  Python minimal 3.9 diperlukan.")
        ok = False
    console.print(f"  Config file   : {CONFIG_PATH} {'(ada)' if CONFIG_PATH.exists() else '(belum ada)'}")
    console.print(f"  Provider      : {config.provider}")
    console.print(f"  Model         : {config.model}")
    console.print(f"  Base URL      : {config.base_url}")
    console.print(f"  API key       : {config.masked_key()}")
    console.print(f"  Tavily key    : {'diset' if config.tavily_api_key else 'tidak (web search pakai DuckDuckGo)'}")

    problem = config.validate()
    if problem:
        console.error(f"  Validasi      : {problem}")
        ok = False
    else:
        console.success("  Validasi      : OK")

    workspace = config.workspace_path
    try:
        workspace.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=str(workspace), prefix=".mta-check-", delete=True):
            pass
        console.success(f"  Workspace     : {workspace} (dapat ditulis)")
    except OSError as exc:
        console.error(f"  Workspace     : tidak dapat ditulis ({exc})")
        ok = False

    memory = MemoryStore()
    registry = build_registry(config, memory, lambda tool, args: False)
    console.print(f"  Tools         : {len(registry.names())} ({', '.join(registry.names())})")
    console.print(f"  Memori        : {memory.count()} catatan")

    if problem is None:
        console.print("  Koneksi LLM   : menguji...")
        client = LLMClient(config, timeout=20.0)
        try:
            models = client.list_models()
            preview = ", ".join(models[:5]) if models else "(kosong)"
            console.success(f"  Koneksi LLM   : OK ({len(models)} model tersedia: {preview})")
        except LLMError as exc:
            console.error(f"  Koneksi LLM   : gagal - {exc}")
            ok = False
        except Exception as exc:
            console.error(f"  Koneksi LLM   : gagal - {exc}")
            ok = False
        finally:
            client.close()

    console.print()
    if ok:
        console.success("Semua pemeriksaan lulus. Jalankan 'mta' untuk mulai.")
        return 0
    console.warn("Ada masalah yang perlu diperbaiki. Jalankan 'mta setup' bila perlu.")
    return 1


def cmd_talents() -> int:
    console = Console()
    console.bold("Talent (mode keahlian)")
    for name, talent in TALENTS.items():
        console.print(f"  • {name:<11} {talent['label']:<12} {talent['description']}")
    console.print("\nTool yang tersedia untuk semua talent:")
    config = load_config()
    config.ensure_workspace()
    memory = MemoryStore()
    registry = build_registry(config, memory, lambda tool, args: False)
    for tool in registry.tools():
        suffix = "  [butuh izin]" if tool.requires_approval else ""
        console.print(f"  • {tool.name:<14} {tool.description.splitlines()[0]}{suffix}")
    return 0


def cmd_config() -> int:
    console = Console()
    config = load_config()
    console.bold("Konfigurasi MTA")
    console.print(f"  File        : {CONFIG_PATH}")
    for key, value in config.to_dict().items():
        if key == "api_key":
            value = config.masked_key()
        elif key == "tavily_api_key":
            value = "diset" if value else "(kosong)"
        console.print(f"  {key:<18}: {value}")
    console.dim(
        "\nOverride via env: MTA_PROVIDER, MTA_MODEL, MTA_BASE_URL, MTA_API_KEY, "
        "MTA_WORKSPACE, MTA_AUTO_APPROVE."
    )
    return 0
