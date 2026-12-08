# AGENTS.md

Panduan untuk agent/AI yang bekerja di repository ini.

## Ringkasan

MTA (Multi-Talent Agent) adalah aplikasi CLI Python yang bisa diinstal di PC. Agent memakai API LLM OpenAI-compatible dengan function calling. Tidak ada dependency berat selain `httpx`.

## Perintah penting

```bash
pip install -e '.[dev]'
pytest                                   # jalankan semua test
PYTHONPATH=src python3 -m multitalent_agent --help
PYTHONPATH=src python3 -m multitalent_agent talents
python3 -m pip wheel . -w /tmp/wheels --no-deps   # cek packaging
```

## Arsitektur

- `cli.py` -> parsing argumen dan dispatch subcommand (`setup`, `doctor`, `talents`, `config`).
- `repl.py` -> `Session`, `Approval`, slash command, readline history.
- `commands.py` -> implementasi subcommand.
- `agent.py` -> loop: kirim messages + schema tool, eksekusi tool call, ulangi sampai jawaban final atau `max_steps`.
- `llm.py` -> klien `/chat/completions` dengan streaming SSE, parsing tool call, retry 429/5xx.
- `config.py` -> `Config`, preset provider, env override, file `~/.multitalent/config.json`.
- `memory.py` -> memori JSON persisten.
- `prompts.py` -> `TALENTS` dan system prompt.
- `talents/` -> definisi tool; setiap modul punya `register(registry, config)`.
- `talents/base.py` -> `Tool`, `ToolRegistry`, `ToolError`; approval dijalankan di registry.

## Konvensi

- Kode harus kompatibel Python 3.9: gunakan `from __future__ import annotations`, `typing.Optional/Dict/List`, hindari sintaks 3.10+.
- Semua teks yang dilihat pengguna memakai Bahasa Indonesia.
- Tool mengembalikan string; error tool dikembalikan sebagai `ERROR: ...`, bukan exception yang mematikan loop.
- Jangan menambahkan dependency baru tanpa alasan kuat; `httpx` adalah satu-satunya dependency runtime.
- Jangan memakai mock untuk test tool. Untuk test loop agent, gunakan `FakeClient` yang mengimplementasikan `chat()` (lihat `tests/test_agent.py`).

## Invarian keamanan

- Semua akses file lewat `talents/files.py:resolve_path()` (sandbox workspace, termasuk symlink).
- Tool destruktif wajib `requires_approval=True`.
- `run_shell` wajib melewati `check_command()` (daftar blokir).
- `fetch_url` wajib memanggil `_assert_public_url()` sebelum dan sesudah request (anti-SSRF).
- Jangan pernah mencetak API key; gunakan `Config.masked_key()`.
- Config disimpan dengan permission 600 di POSIX.

## Menambah tool baru

1. Buat fungsi murni di modul `talents/` yang menerima path workspace/config dan mengembalikan string.
2. Daftarkan `Tool(...)` di fungsi `register()` modul tersebut.
3. Panggil `register()` di `talents/__init__.py:build_registry()`.
4. Tambahkan test di `tests/` (jalur sukses, validasi argumen, dan pembatasan keamanan bila relevan).
