#!/usr/bin/env bash
set -eu

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="${PYTHON:-python3}"
VENV="${MTA_VENV:-$HOME/.multitalent/venv}"
BIN_DIR="${MTA_BIN_DIR:-$HOME/.local/bin}"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "Error: '$PYTHON_BIN' tidak ditemukan. Install Python 3.9+ terlebih dahulu." >&2
  exit 1
fi

if ! "$PYTHON_BIN" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)'; then
  echo "Error: Python 3.9+ diperlukan. Versi saat ini:" >&2
  "$PYTHON_BIN" --version >&2
  exit 1
fi

echo "==> Membuat virtual environment di $VENV"
if ! "$PYTHON_BIN" -m venv "$VENV"; then
  echo "Error: gagal membuat venv. Di Debian/Ubuntu coba: sudo apt install python3-venv" >&2
  exit 1
fi

echo "==> Memasang MTA"
"$VENV/bin/python" -m pip install --upgrade pip >/dev/null
"$VENV/bin/python" -m pip install "$ROOT"

echo "==> Membuat launcher di $BIN_DIR"
mkdir -p "$BIN_DIR"
ln -sf "$VENV/bin/mta" "$BIN_DIR/mta"

case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *)
    echo
    echo "Catatan: $BIN_DIR belum ada di PATH."
    echo "Tambahkan baris ini ke ~/.bashrc atau ~/.zshrc, lalu buka terminal baru:"
    echo "  export PATH=\"$BIN_DIR:\$PATH\""
    ;;
esac

echo
"$BIN_DIR/mta" --version
echo "Instalasi selesai."
echo "Langkah berikutnya:"
echo "  1. mta setup     -> pilih provider dan masukkan API key"
echo "  2. mta doctor    -> cek koneksi"
echo "  3. mta           -> mulai mengobrol dengan agent"
