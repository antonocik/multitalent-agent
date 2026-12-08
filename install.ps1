$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Python = if ($env:PYTHON) { $env:PYTHON } else { "python" }
$Venv = if ($env:MTA_VENV) { $env:MTA_VENV } else { Join-Path $HOME ".multitalent\venv" }
$BinDir = if ($env:MTA_BIN_DIR) { $env:MTA_BIN_DIR } else { Join-Path $HOME ".multitalent\bin" }

if (-not (Get-Command $Python -ErrorAction SilentlyContinue)) {
    Write-Error "Python tidak ditemukan. Install Python 3.9+ dari https://python.org lalu buka terminal baru."
    exit 1
}

& $Python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)"
if ($LASTEXITCODE -ne 0) {
    Write-Error "Python 3.9+ diperlukan. Versi saat ini: $(& $Python --version)"
    exit 1
}

Write-Host "==> Membuat virtual environment di $Venv"
& $Python -m venv $Venv

Write-Host "==> Memasang MTA"
& "$Venv\Scripts\python.exe" -m pip install --upgrade pip | Out-Null
& "$Venv\Scripts\python.exe" -m pip install $Root
if ($LASTEXITCODE -ne 0) {
    Write-Error "Instalasi paket gagal."
    exit 1
}

Write-Host "==> Membuat launcher di $BinDir"
New-Item -ItemType Directory -Force -Path $BinDir | Out-Null
$Launcher = Join-Path $BinDir "mta.cmd"
$LauncherContent = "@echo off`r`n`"$Venv\Scripts\python.exe`" -m multitalent_agent %*`r`n"
Set-Content -Path $Launcher -Value $LauncherContent -Encoding ASCII

$UserPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($null -eq $UserPath) { $UserPath = "" }
if ($UserPath -notlike "*$BinDir*") {
    [Environment]::SetEnvironmentVariable("Path", "$UserPath;$BinDir", "User")
    Write-Host "PATH pengguna diperbarui. Buka terminal baru agar perintah 'mta' tersedia."
}
$env:Path = "$env:Path;$BinDir"

Write-Host ""
& $Launcher --version
Write-Host "Instalasi selesai."
Write-Host "Langkah berikutnya:"
Write-Host "  1. mta setup     -> pilih provider dan masukkan API key"
Write-Host "  2. mta doctor    -> cek koneksi"
Write-Host "  3. mta           -> mulai mengobrol dengan agent"
