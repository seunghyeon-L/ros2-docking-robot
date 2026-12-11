# Flash the micro-ROS firmware built in WSL (pio run -e esp32dev) to the ESP32 from Windows.
# Why: the micro-ROS build only works in WSL, but USB is easiest from Windows (no usbipd needed).
# Usage (PowerShell, ESP32 plugged into this PC by USB):
#   powershell -ExecutionPolicy Bypass -File project\sw\esp32_pio\flash_from_windows.ps1            # auto-detect COM port
#   powershell -ExecutionPolicy Bypass -File project\sw\esp32_pio\flash_from_windows.ps1 -Port COM5
#   add -CheckOnly to only copy the files and show the detected port without writing
param([string]$Port = '', [switch]$CheckOnly)
$ErrorActionPreference = 'Stop'

$py      = Join-Path $env:USERPROFILE '.venvs\pio\Scripts\python.exe'
$esptool = Join-Path $env:USERPROFILE '.platformio\packages\tool-esptoolpy\esptool.py'
$boot0   = Get-ChildItem (Join-Path $env:USERPROFILE '.platformio\packages') -Directory -Filter 'framework-arduinoespressif32*' |
           ForEach-Object { Join-Path $_.FullName 'tools\partitions\boot_app0.bin' } |
           Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not (Test-Path $py))      { throw "PlatformIO python not found: $py" }
if (-not (Test-Path $esptool)) { throw "esptool.py not found: $esptool" }
if (-not $boot0)               { throw 'boot_app0.bin not found in PlatformIO packages' }

# 1) copy the WSL build output to a Windows temp folder
$dst = Join-Path $env:TEMP 'esp32_flash'
New-Item -ItemType Directory -Force $dst | Out-Null
$dstWsl = '/mnt/' + $dst.Substring(0,1).ToLower() + ($dst.Substring(2) -replace '\\','/')
wsl -d Ubuntu-24.04 -- bash -c "cp ~/work/ros2-docking-robot/project/sw/esp32_pio/.pio/build/esp32dev/bootloader.bin ~/work/ros2-docking-robot/project/sw/esp32_pio/.pio/build/esp32dev/partitions.bin ~/work/ros2-docking-robot/project/sw/esp32_pio/.pio/build/esp32dev/firmware.bin '$dstWsl/'"
foreach ($f in 'bootloader.bin','partitions.bin','firmware.bin') {
  $p = Join-Path $dst $f
  if (-not (Test-Path $p)) { throw "missing $p (build in WSL first: pio run -e esp32dev)" }
  '{0,-15} {1,8} bytes  {2}' -f $f, (Get-Item $p).Length, (Get-Item $p).LastWriteTime
}

# 2) find the ESP32 COM port (CP2102 = Silicon Labs CP210x USB to UART Bridge)
if (-not $Port) {
  $cand = Get-CimInstance Win32_PnPEntity | Where-Object { $_.Name -match '\((COM\d+)\)' -and $_.Name -match 'CP210|Silicon Labs|USB.*UART|USB Serial' }
  if ($cand) { $Port = [regex]::Match(($cand | Select-Object -First 1).Name, 'COM\d+').Value; "detected: $(($cand | Select-Object -First 1).Name)" }
}
if (-not $Port) {
  'No ESP32 COM port found. Check the USB cable (must be a data cable) and the CP210x driver in Device Manager.'
  Get-CimInstance Win32_PnPEntity | Where-Object { $_.Name -match '\(COM\d+\)' } | Select-Object -ExpandProperty Name
  exit 1
}
"port: $Port"
if ($CheckOnly) { 'CheckOnly: not writing.'; exit 0 }

# 3) write (offsets for ESP32 Arduino: bootloader 0x1000, partitions 0x8000, boot_app0 0xe000, app 0x10000)
& $py $esptool --chip esp32 --port $Port --baud 921600 --before default_reset --after hard_reset `
  write_flash -z --flash_mode keep --flash_freq keep --flash_size keep `
  0x1000 (Join-Path $dst 'bootloader.bin') 0x8000 (Join-Path $dst 'partitions.bin') `
  0xe000 $boot0 0x10000 (Join-Path $dst 'firmware.bin')
if ($LASTEXITCODE -ne 0) { throw "esptool failed ($LASTEXITCODE). If it cannot connect, hold the ESP32 BOOT button while it says Connecting..." }
'DONE: firmware written. Unplug from this PC and plug the ESP32 into the Raspberry Pi.'
