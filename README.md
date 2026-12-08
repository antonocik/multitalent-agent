# MTA - Multi-Talent Agent

Agent AI multi-talent yang bisa diinstal langsung di PC (Windows, Linux, macOS). MTA bukan sekadar chatbot: ia bisa membaca dan menulis file, menjalankan Python dan perintah terminal, mencari informasi di web, menghitung, dan mengingat catatan antar sesi.

Tidak perlu Docker. Cukup Python 3.9+ dan satu API key LLM, atau Ollama untuk pemakaian offline.

```
  __  __ _____  _
 |  \/  |_   _|/ \     MTA - Multi-Talent Agent
 | |\/| | | | / _ \    Agent AI yang tinggal di PC kamu
 |_|  |_| |_/_/   \_\
```

## Fitur

- **7 talent**: general, coder, researcher, writer, analyst, tutor, sysadmin.
- **12 tool nyata**: file, shell, Python, web search, fetch URL, memori, waktu.
- **9 provider**: OpenAI, Gemini, OpenRouter, Groq, DeepSeek, Mistral, Ollama, LM Studio, dan endpoint OpenAI-compatible lain.
- **Mode interaktif** dengan slash command, riwayat, dan streaming jawaban.
- **Sekali jalan** (`mta "..."`) cocok untuk otomasi dan pipe.
- **Memori jangka panjang** yang tersimpan di `~/.multitalent/memory.json`.
- **Aman secara default**: sandbox workspace, konfirmasi tool berisiko, blokir perintah destruktif, blokir akses ke alamat lokal.
- **Cross-platform**: Windows, Linux, macOS.

## Prasyarat

- Python **3.9 atau lebih baru** (`python3 --version`).
- Salah satu:
  - API key provider LLM (OpenAI, Gemini, Groq, OpenRouter, DeepSeek, Mistral), atau
  - [Ollama](https://ollama.com) untuk model lokal/offline.

## Instalasi

### Opsi 1 - Installer otomatis

Linux/macOS:

```bash
chmod +x install.sh
./install.sh
```

Windows:

- Cara termudah: klik dua kali **`install.bat`**.
- Atau lewat PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

Installer membuat virtual environment di `~/.multitalent/venv`, memasang MTA, dan menaruh perintah `mta` di `~/.local/bin` (Linux/macOS) atau `%USERPROFILE%\.multitalent\bin` (Windows).

### Opsi 2 - pipx (disarankan untuk Python apps)

```bash
pipx install .
```

### Opsi 3 - venv manual

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install .
mta setup
```

### Opsi 4 - pip biasa

```bash
pip install .
```

Jika perintah `mta` tidak ditemukan setelah instalasi, tambahkan folder script Python ke `PATH` (Linux/macOS biasanya `~/.local/bin`).

## Konfigurasi

Jalankan wizard:

```bash
mta setup
```

Atau atur lewat environment variable:

```bash
export OPENAI_API_KEY="sk-..."
mta --provider openai --model gpt-4o-mini
```

### Provider yang didukung

| Provider | Env API key | Base URL default | Model default |
|---|---|---|---|
| `openai` | `OPENAI_API_KEY` | `https://api.openai.com/v1` | `gpt-4o-mini` |
| `gemini` | `GEMINI_API_KEY` | `https://generativelanguage.googleapis.com/v1beta/openai` | `gemini-2.0-flash` |
| `openrouter` | `OPENROUTER_API_KEY` | `https://openrouter.ai/api/v1` | `openai/gpt-4o-mini` |
| `groq` | `GROQ_API_KEY` | `https://api.groq.com/openai/v1` | `llama-3.3-70b-versatile` |
| `deepseek` | `DEEPSEEK_API_KEY` | `https://api.deepseek.com/v1` | `deepseek-chat` |
| `mistral` | `MISTRAL_API_KEY` | `https://api.mistral.ai/v1` | `mistral-large-latest` |
| `ollama` | - | `http://localhost:11434/v1` | `llama3.1` |
| `lmstudio` | - | `http://localhost:1234/v1` | `local-model` |
| `custom` | `MTA_API_KEY` (opsional) | ditentukan sendiri | ditentukan sendiri |

`MTA_API_KEY` juga bisa dipakai untuk semua provider sebagai fallback.

### Memakai Ollama (offline, tanpa API key)

```bash
# Install Ollama dari https://ollama.com, lalu:
ollama pull llama3.1
ollama serve          # biasanya sudah berjalan otomatis

mta setup             # pilih "Ollama"
# atau langsung:
mta --provider ollama --model llama3.1
```

Model yang mendukung tool calling lebih cocok, misalnya `llama3.1`, `qwen2.5`, atau `mistral-nemo`.

## Cara pakai

### Mode interaktif

```bash
mta
```

Contoh sesi:

```
mta> ringkas isi README.md lalu buatkan TODO.md dari bagian yang belum selesai
mta> /talent coder
mta> buat script rename_file.py, jalankan, dan perbaiki jika error
mta> /memory
mta> /exit
```

### Sekali jalan

```bash
mta "buatkan file catatan.md berisi ringkasan git log 10 commit terakhir"
mta --talent researcher "bandingkan 3 framework Python untuk web, sertakan sumber"
mta --talent analyst "baca data.csv, hitung rata-rata kolom harga, buat ringkasan"
mta --yes --talent sysadmin "cek penggunaan disk dan 5 file terbesar di workspace"
```

### Pipe / otomasi

```bash
echo "jelaskan isi file main.py" | mta
cat error.log | mta --talent coder "analisis error ini dan beri solusi"
```

### Slash command

| Command | Fungsi |
|---|---|
| `/help` | Daftar bantuan |
| `/talent [nama]` | Lihat/ganti talent |
| `/model [nama]` | Lihat/ganti model |
| `/provider [nama]` | Lihat/ganti provider |
| `/workspace [path]` | Lihat/ganti folder kerja |
| `/tools` | Daftar tool |
| `/memory [query]` | Lihat/cari memori |
| `/memory clear` | Hapus memori |
| `/remember <teks>` | Simpan catatan |
| `/yes` / `/no` | Izinkan otomatis / konfirmasi manual |
| `/stream` | Toggle streaming |
| `/clear` | Hapus konteks percakapan |
| `/config` | Tampilkan konfigurasi |
| `/exit` | Keluar |

## Talent

| Talent | Cocok untuk |
|---|---|
| `general` | Tugas sehari-hari, serba bisa |
| `coder` | Menulis, membaca, menjalankan, dan memperbaiki kode |
| `researcher` | Riset web, membandingkan sumber, sitasi URL |
| `writer` | Artikel, email, laporan, konten kreatif |
| `analyst` | Hitungan, pengolahan data, ringkasan analitis |
| `tutor` | Penjelasan bertahap dengan contoh |
| `sysadmin` | Terminal, file, dan konfigurasi sistem |

Semua talent memakai tool yang sama; yang berbeda adalah prioritas dan gaya kerjanya.

## Tool

| Tool | Fungsi | Butuh izin |
|---|---|---|
| `read_file` | Baca file teks, mendukung rentang baris | tidak |
| `write_file` | Tulis/tambah isi file | tidak |
| `list_files` | Daftar file/folder | tidak |
| `search_files` | Cari regex di file (grep) | tidak |
| `delete_path` | Hapus file/folder | **ya** |
| `run_shell` | Jalankan perintah terminal | **ya** |
| `run_python` | Jalankan kode Python | **ya** |
| `web_search` | Cari di internet | tidak |
| `fetch_url` | Ambil isi halaman/API | tidak |
| `remember` | Simpan ke memori | tidak |
| `recall` | Cari memori | tidak |
| `get_datetime` | Tanggal/waktu | tidak |

Saat tool berisiko dipanggil, MTA menampilkan aksinya dan meminta `y` / `t` / `a` (selalu izinkan untuk sesi ini). Gunakan `--yes` hanya untuk tugas yang Anda percayai.

## Keamanan

- **Sandbox workspace**: path absolut di luar workspace, `../`, dan symlink yang keluar workspace ditolak.
- **Konfirmasi eksplisit** untuk shell, Python, dan penghapusan.
- **Daftar blokir** perintah destruktif seperti `rm -rf /`, `mkfs`, `dd of=/dev/...`, `shutdown`, fork bomb, dan `curl | sh`.
- **Anti-SSRF**: `fetch_url` menolak alamat loopback/privat/link-local. Buka dengan `MTA_ALLOW_LOCAL_FETCH=1` hanya bila perlu.
- **Batas eksekusi**: timeout 300 detik, output dipotong, ukuran file dibatasi.
- **Config privat**: `~/.multitalent/config.json` disimpan dengan permission `600` di Linux/macOS.
- **Tanpa telemetri**: MTA hanya menghubungi provider LLM, Tavily (jika key diisi), dan URL yang diminta.

Catatan: isi file yang dibaca agent dikirim ke provider LLM sebagai konteks. Jangan arahkan agent ke file berisi rahasia kecuali Anda mempercayai provider dan koneksinya.

## Konfigurasi lanjutan

File konfigurasi: `~/.multitalent/config.json` (bisa diubah lewat `MTA_CONFIG`).

Prioritas: **environment variable > file config > default**.

| Env | Fungsi |
|---|---|
| `MTA_PROVIDER` | Provider LLM |
| `MTA_MODEL` | Nama model |
| `MTA_BASE_URL` | Base URL OpenAI-compatible |
| `MTA_API_KEY` | API key (fallback semua provider) |
| `MTA_WORKSPACE` | Folder kerja agent |
| `MTA_TALENT` | Talent default |
| `MTA_TEMPERATURE` | Kreativitas model (0-2) |
| `MTA_MAX_STEPS` | Batas langkah tool per permintaan |
| `MTA_AUTO_APPROVE` | `1` untuk mengizinkan tool berisiko otomatis |
| `MTA_ALLOW_LOCAL_FETCH` | `1` untuk mengizinkan fetch ke alamat lokal |
| `MTA_STREAM` | `0` untuk mematikan streaming |
| `TAVILY_API_KEY` | Pencarian web Tavily (opsional, lebih andal) |
| `MTA_CONFIG` | Lokasi file config |
| `MTA_HOME` | Folder data MTA (default `~/.multitalent`) |

Tanpa Tavily, `web_search` mencoba DuckDuckGo lalu Bing secara otomatis. Untuk pemakaian intensif, daftar API key Tavily gratis di [tavily.com](https://tavily.com).

## Perintah CLI

```bash
mta                  # mode interaktif
mta "prompt"         # sekali jalan
mta setup            # wizard konfigurasi
mta doctor           # cek config, workspace, dan koneksi LLM
mta talents          # daftar talent dan tool
mta config           # tampilkan konfigurasi aktif
mta --help
mta --version
```

## Troubleshooting

| Masalah | Solusi |
|---|---|
| `API key belum diset` | Jalankan `mta setup` atau ekspor env API key provider |
| `HTTP 401` | API key salah/kadaluarsa; cek `mta config` |
| `HTTP 429` | Rate limit/kuota habis; tunggu atau ganti model |
| `Tidak bisa terhubung ke http://localhost:11434` | Jalankan `ollama serve`, pastikan model sudah di-`pull` |
| `mta: command not found` | Tambahkan `~/.local/bin` (atau `%USERPROFILE%\.multitalent\bin`) ke `PATH`, buka terminal baru |
| PowerShell menolak script | Jalankan dengan `-ExecutionPolicy Bypass` seperti contoh di atas |
| Web search gagal | Set `TAVILY_API_KEY` atau coba lagi (DuckDuckGo bisa membatasi) |
| Model tidak memanggil tool | Pilih model yang mendukung function calling, misalnya `llama3.1` atau `gpt-4o-mini` |

## Pengembangan

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
pytest
```

Menjalankan tanpa instalasi:

```bash
PYTHONPATH=src python3 -m multitalent_agent --help
```

### Struktur proyek

```
src/multitalent_agent/
  cli.py          # entry point, argumen CLI
  repl.py         # mode interaktif + approval
  commands.py     # setup, doctor, talents, config
  agent.py        # loop tool-calling
  llm.py          # klien OpenAI-compatible (streaming + retry)
  config.py       # config, preset provider, env override
  memory.py       # memori jangka panjang
  prompts.py      # system prompt + persona talent
  console.py      # output berwarna
  talents/
    base.py       # Tool & ToolRegistry
    files.py      # baca/tulis/cari/hapus file
    shell.py      # run_shell + daftar blokir
    python_exec.py
    web.py        # web_search + fetch_url
    memory_tool.py
    datetime_tool.py
tests/            # test suite (pytest)
```

## Lisensi

MIT. Lihat [LICENSE](LICENSE).
