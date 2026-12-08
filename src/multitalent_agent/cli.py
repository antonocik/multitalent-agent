from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional

from . import __version__
from .agent import Agent
from .commands import cmd_config, cmd_doctor, cmd_setup, cmd_talents
from .config import Config, load_config, provider_names, set_provider
from .console import Console
from .llm import LLMClient, LLMError
from .memory import MemoryStore
from .prompts import TALENTS
from .repl import Approval, Session, setup_readline
from .talents import build_registry


def _utf8_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def _run_once(config: Config, prompt: str, console: Console) -> int:
    memory = MemoryStore()
    approval = Approval(config, console)
    registry = build_registry(config, memory, approval)
    client = LLMClient(config)
    agent = Agent(config, client, registry, memory, console)
    try:
        agent.run(prompt)
        return 0
    except LLMError as exc:
        console.error(f"Error: {exc}")
        return 1
    except KeyboardInterrupt:
        console.print()
        console.warn("Dibatalkan.")
        return 130
    finally:
        client.close()


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mta",
        description="MTA - agent AI multi-talent yang bisa diinstal di PC.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Contoh:\n"
            "  mta                                             mode interaktif\n"
            '  mta "buatkan script python untuk rename file"   sekali jalan\n'
            "  mta --provider ollama --model llama3.1\n"
            "  mta --talent coder --yes\n"
            "  mta setup                                       wizard konfigurasi\n"
            "  mta doctor                                      cek konfigurasi & koneksi\n"
            "  mta talents                                     daftar talent & tool\n"
        ),
    )
    parser.add_argument("prompt", nargs="*", help="permintaan sekali jalan (tanpa ini: mode interaktif)")
    parser.add_argument("--provider", choices=provider_names(), help="provider LLM")
    parser.add_argument("--model", help="nama model")
    parser.add_argument("--base-url", help="base URL OpenAI-compatible (termasuk /v1)")
    parser.add_argument("--api-key", help="API key (lebih baik pakai env atau mta setup)")
    parser.add_argument("--workspace", help="folder kerja agent")
    parser.add_argument("--talent", choices=list(TALENTS), help="talent/mode keahlian")
    parser.add_argument("--temperature", type=float, help="kreativitas model (0-2)")
    parser.add_argument("--max-steps", type=int, help="batas langkah tool per permintaan")
    parser.add_argument("-y", "--yes", action="store_true", help="izinkan otomatis tool berisiko")
    parser.add_argument("--no-stream", action="store_true", help="matikan streaming jawaban")
    parser.add_argument("-v", "--verbose", action="store_true", help="tampilkan detail tambahan")
    parser.add_argument("--version", action="version", version=f"mta {__version__}")
    return parser


def _main(argv: Optional[List[str]] = None) -> int:
    _utf8_streams()
    args_list = list(sys.argv[1:] if argv is None else argv)

    commands = {
        "setup": cmd_setup,
        "doctor": cmd_doctor,
        "talents": cmd_talents,
        "config": cmd_config,
    }
    if args_list and args_list[0] in commands:
        return commands[args_list[0]]()

    args = _build_parser().parse_args(args_list)

    config = load_config()
    if args.provider and args.provider != config.provider:
        set_provider(config, args.provider)
    if args.model:
        config.model = args.model
    if args.base_url:
        config.base_url = args.base_url
    if args.api_key:
        config.api_key = args.api_key
    if args.workspace:
        config.workspace = str(Path(args.workspace).expanduser().resolve())
    if args.talent:
        config.talent = args.talent
    if args.temperature is not None:
        config.temperature = max(0.0, min(2.0, args.temperature))
    if args.max_steps:
        config.max_steps = max(1, args.max_steps)
    if args.yes:
        config.auto_approve = True
    if args.no_stream:
        config.stream = False
    if args.verbose:
        config.verbose = True

    console = Console()
    config.ensure_workspace()

    prompt = " ".join(args.prompt).strip()
    if not prompt and not sys.stdin.isatty():
        try:
            prompt = sys.stdin.read().strip()
        except Exception:
            prompt = ""

    problem = config.validate()
    if problem:
        console.error(f"Konfigurasi belum siap: {problem}")
        console.print("Jalankan 'mta setup' untuk mengatur provider, API key, dan model.")
        return 2

    if prompt:
        return _run_once(config, prompt, console)

    session = Session(config, console)
    setup_readline()
    try:
        session.run()
    finally:
        session.close()
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    try:
        return _main(argv)
    except BrokenPipeError:
        try:
            sys.stdout.close()
        except Exception:
            pass
        return 0


if __name__ == "__main__":
    sys.exit(main())
