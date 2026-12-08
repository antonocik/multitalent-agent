from __future__ import annotations

import atexit
import sys
from pathlib import Path

from . import __version__
from .agent import Agent
from .config import APP_DIR, CONFIG_PATH, PRESETS, Config, provider_names, set_provider
from .console import Console
from .llm import LLMClient, LLMError
from .memory import MemoryStore
from .prompts import TALENTS
from .talents import build_registry
from .talents.base import Tool

BANNER = r"""
  __  __ _____  _
 |  \/  |_   _|/ \     MTA - Multi-Talent Agent
 | |\/| | | | / _ \    v{version}
 | |  | | | |/ ___ \   Agent AI yang tinggal di PC kamu
 |_|  |_| |_/_/   \_\
"""

HELP_TEXT = """
Perintah yang tersedia:
  /help              tampilkan bantuan ini
  /talent [nama]     lihat/ganti talent (general, coder, researcher, writer, analyst, tutor, sysadmin)
  /model [nama]      lihat/ganti model LLM
  /provider [nama]   lihat/ganti provider
  /workspace [path]  lihat/ganti folder kerja
  /tools             daftar tool yang bisa dipakai agent
  /memory [query]    lihat/cari memori jangka panjang
  /memory clear      hapus semua memori
  /remember <teks>   simpan catatan ke memori
  /yes               izinkan otomatis semua tool berisiko
  /no                kembalikan konfirmasi manual
  /stream            aktif/nonaktifkan streaming jawaban
  /clear             hapus konteks percakapan (memori tetap)
  /config            tampilkan konfigurasi aktif
  /exit              keluar

Tips:
  - Tulis permintaan biasa tanpa garis miring untuk mengobrol dengan agent.
  - Agent bisa membaca/menulis file, menjalankan Python & shell, mencari web, dan mengingat catatan.
  - Operasi berisiko selalu meminta izin kecuali kamu mengaktifkan /yes.
"""


class Approval:
    def __init__(self, config: Config, console: Console) -> None:
        self.auto = config.auto_approve
        self.console = console

    def __call__(self, tool: Tool, args: dict) -> bool:
        if self.auto:
            return True
        description = tool.describe_call(args)
        if not sys.stdin.isatty():
            self.console.warn(
                f"Tool '{tool.name}' butuh persetujuan ({description}), tetapi input bukan terminal. "
                "Jalankan ulang dengan --yes bila mempercayai tugas ini."
            )
            return False
        self.console.warn(f"\n⚠ MTA meminta izin: {description}")
        try:
            answer = input("  Izinkan? [y]a / [t]idak / [a]selalu: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            return False
        if answer in ("a", "always", "selalu"):
            self.auto = True
            self.console.info("  Semua tool berisiko akan diizinkan untuk sesi ini.")
            return True
        return answer in ("y", "ya", "yes", "ok", "boleh")


def _banner(console: Console, config: Config) -> None:
    console.info(BANNER.format(version=__version__).rstrip())
    talent = TALENTS.get(config.talent, TALENTS["general"])
    console.print(
        f"  Provider : {config.provider}  |  Model: {config.model}\n"
        f"  Talent   : {talent['label']}  |  Workspace: {config.workspace_path}\n"
        f"  Izin     : {'otomatis' if config.auto_approve else 'manual'}  |  Ketik /help untuk bantuan\n"
    )


def setup_readline() -> None:
    try:
        import readline
    except ImportError:
        return

    history = APP_DIR / "history"

    def _save_history() -> None:
        try:
            history.parent.mkdir(parents=True, exist_ok=True)
            readline.write_history_file(str(history))
        except Exception:
            pass

    try:
        if history.exists():
            readline.read_history_file(str(history))
        readline.set_history_length(1000)
        atexit.register(_save_history)
    except Exception:
        pass


class Session:
    def __init__(self, config: Config, console: Console) -> None:
        self.config = config
        self.console = console
        self.memory = MemoryStore()
        self.approval = Approval(config, console)
        self.registry = build_registry(config, self.memory, self.approval)
        self.client = LLMClient(config)
        self.agent = Agent(config, self.client, self.registry, self.memory, console)

    def close(self) -> None:
        self.client.close()

    def _rebuild_registry(self) -> None:
        self.registry = build_registry(self.config, self.memory, self.approval)
        self.agent.registry = self.registry

    def _print_config(self) -> None:
        config = self.config
        talent = TALENTS.get(config.talent, TALENTS["general"])
        self.console.print(
            f"  Config file : {CONFIG_PATH}\n"
            f"  Provider    : {config.provider}\n"
            f"  Model       : {config.model}\n"
            f"  Base URL    : {config.base_url}\n"
            f"  API key     : {config.masked_key()}\n"
            f"  Talent      : {config.talent} ({talent['label']})\n"
            f"  Workspace   : {config.workspace_path}\n"
            f"  Temperature : {config.temperature}\n"
            f"  Max steps   : {config.max_steps}\n"
            f"  Streaming   : {'ya' if config.stream else 'tidak'}\n"
            f"  Izin tools  : {'otomatis' if self.approval.auto else 'manual'}\n"
            f"  Memori      : {self.memory.count()} catatan"
        )

    def handle_command(self, line: str) -> bool:
        parts = line[1:].strip().split(maxsplit=1)
        command = parts[0].lower() if parts else ""
        argument = parts[1].strip() if len(parts) > 1 else ""

        if command in ("exit", "quit", "q"):
            return False
        if command in ("help", "h", "?"):
            self.console.print(HELP_TEXT.rstrip())
        elif command == "clear":
            self.agent.reset()
            self.console.success("Konteks percakapan dihapus. Memori jangka panjang tetap tersimpan.")
        elif command == "talent":
            if not argument:
                for name, talent in TALENTS.items():
                    marker = "→" if name == self.config.talent else " "
                    self.console.print(f" {marker} {name:<11} {talent['label']:<12} {talent['description']}")
            elif argument not in TALENTS:
                self.console.warn(f"Talent '{argument}' tidak ada. Pilihan: {', '.join(TALENTS)}")
            else:
                self.config.talent = argument
                self.agent.reset()
                self.console.success(f"Talent diubah ke {TALENTS[argument]['label']}. Konteks percakapan direset.")
        elif command == "model":
            if argument:
                self.config.model = argument
                self.console.success(f"Model diubah ke {argument}.")
            else:
                self.console.info(f"Model aktif: {self.config.model}")
        elif command == "provider":
            if not argument:
                self.console.info(f"Provider aktif: {self.config.provider} ({self.config.base_url})")
            elif argument not in PRESETS:
                self.console.warn(f"Provider '{argument}' tidak ada. Pilihan: {', '.join(provider_names())}")
            else:
                set_provider(self.config, argument)
                self.console.success(
                    f"Provider diubah ke {argument}. Model: {self.config.model}, base URL: {self.config.base_url}"
                )
                problem = self.config.validate()
                if problem:
                    self.console.warn(problem)
        elif command == "workspace":
            if not argument:
                self.console.info(f"Workspace aktif: {self.config.workspace_path}")
            else:
                path = Path(argument).expanduser().resolve()
                path.mkdir(parents=True, exist_ok=True)
                self.config.workspace = str(path)
                self._rebuild_registry()
                self.console.success(f"Workspace diubah ke {path}.")
        elif command == "tools":
            for tool in self.registry.tools():
                suffix = "  [butuh izin]" if tool.requires_approval else ""
                self.console.print(f"  • {tool.name:<14} {tool.description.splitlines()[0]}{suffix}")
        elif command == "memory":
            if argument.lower() == "clear":
                count = self.memory.clear()
                self.console.success(f"{count} catatan memori dihapus.")
            else:
                items = self.memory.search(argument, 20) if argument else self.memory.recent(15)
                self.console.print(self.memory.format_items(items))
        elif command == "remember":
            if not argument:
                self.console.warn("Contoh: /remember Saya suka jawaban singkat")
            else:
                item = self.memory.add(argument)
                self.console.success(f"Catatan #{item['id']} disimpan.")
        elif command == "yes":
            self.approval.auto = True
            self.config.auto_approve = True
            self.console.success("Semua tool berisiko akan diizinkan otomatis untuk sesi ini.")
        elif command == "no":
            self.approval.auto = False
            self.config.auto_approve = False
            self.console.success("Konfirmasi manual diaktifkan kembali.")
        elif command == "stream":
            self.config.stream = not self.config.stream
            self.console.success(f"Streaming {'diaktifkan' if self.config.stream else 'dimatikan'}.")
        elif command == "config":
            self._print_config()
        elif command == "":
            self.console.warn("Perintah kosong. Ketik /help.")
        else:
            self.console.warn(f"Perintah '/{command}' tidak dikenal. Ketik /help.")
        return True

    def run(self) -> None:
        _banner(self.console, self.config)
        prompt_text = "\033[36mmta>\033[0m " if self.console.color else "mta> "
        while True:
            try:
                line = input(prompt_text)
            except EOFError:
                self.console.print()
                break
            except KeyboardInterrupt:
                self.console.print()
                self.console.dim("(Ctrl+C) Ketik /exit untuk keluar.")
                continue
            line = line.strip()
            if not line:
                continue
            if line.startswith("/"):
                if not self.handle_command(line):
                    break
                continue
            try:
                self.agent.run(line)
            except LLMError as exc:
                self.console.error(f"Error: {exc}")
            except KeyboardInterrupt:
                self.console.print()
                self.console.warn("Permintaan dibatalkan.")
        self.console.dim("Sampai jumpa! 👋")
