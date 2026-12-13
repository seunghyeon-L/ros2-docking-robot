# Build the firmware in WSL and flash it THROUGH THE PI (the ESP32 stays plugged into the Pi).
# Usage (repo folder), after committing and pushing main.cpp:
#   powershell -ExecutionPolicy Bypass -File project\sw\esp32_pio\flash_via_pi.ps1 [-VerifyOnly] [-PiHost dockbot]
# Wheels must be off the ground. First-time flashing (bootloader, partitions) is flash_from_windows.ps1. (ASCII only.)
param([switch]$VerifyOnly, [string]$PiHost = 'dockbot')
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
if (git -C $repo status --porcelain -- project/sw/esp32_pio) { throw 'esp32_pio has uncommitted changes: commit and push first (WSL builds from git).' }
$want = (git -C $repo rev-parse --short HEAD).Trim()
$bin = Join-Path $env:TEMP 'fw_via_pi.bin'
$binWsl = '/mnt/' + $bin.Substring(0,1).ToLower() + ($bin.Substring(2) -replace '\\','/')
wsl -d Ubuntu-24.04 -- bash -lc "set -e; cd ~/work/ros2-docking-robot; git pull -q --ff-only; git rev-parse --short HEAD; cd project/sw/esp32_pio; ~/.platformio/penv/bin/pio run -e esp32dev 2>&1 | tail -3; cp .pio/build/esp32dev/firmware.bin '$binWsl'"
if ($LASTEXITCODE -ne 0) { throw "WSL build failed ($LASTEXITCODE)" }
"commit $want, firmware $((Get-Item $bin).Length) bytes"
scp -q -o BatchMode=yes $bin "${PiHost}:fw_via_pi.bin"; if ($LASTEXITCODE -ne 0) { throw 'copy to Pi failed' }
$mode = if ($VerifyOnly) { 'verify' } else { 'write' }
ssh -o BatchMode=yes $PiHost "bash ~/deploy/pi_setup/pi_flash_esp32.sh ~/fw_via_pi.bin $mode"
if ($LASTEXITCODE -ne 0) { throw "flash on Pi failed ($LASTEXITCODE)" }
