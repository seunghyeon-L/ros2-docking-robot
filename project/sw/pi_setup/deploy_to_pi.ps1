# Copy dock_robot + policies + helper scripts from the last git commit to the Pi and build there.
# Usage (repo folder):  powershell -ExecutionPolicy Bypass -File project\sw\pi_setup\deploy_to_pi.ps1 [-PiHost dockbot] [-PackOnly]
# Needs: the Pi is on and "ssh dockbot" works. No sudo. (ASCII only: Windows PowerShell 5.1 misreads UTF-8 without BOM.)
param([string]$PiHost = 'dockbot', [switch]$PackOnly)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
$out = Join-Path $env:TEMP 'dock_deploy'
if (Test-Path $out) { Remove-Item -Recurse -Force $out }
New-Item -ItemType Directory -Force $out | Out-Null

function Invoke-Native([string]$what, [scriptblock]$cmd) { & $cmd; if ($LASTEXITCODE -ne 0) { throw "$what failed ($LASTEXITCODE)" } }

$dirty = git -C $repo status --porcelain -- project/ros2_ws project/learning/models project/sw/pi_setup
if ($dirty) { 'WARNING: these are changed but not committed, so they are NOT copied:'; $dirty }
$commit = (git -C $repo rev-parse --short HEAD).Trim()

# autocrlf=false keeps LF line endings for Linux
Invoke-Native 'pack ros'      { git -C $repo -c core.autocrlf=false archive --format=tar -o "$out\ros.tar" 'HEAD:project/ros2_ws/src' dock_robot }
Invoke-Native 'pack setup'    { git -C $repo -c core.autocrlf=false archive --format=tar -o "$out\pi_setup.tar" 'HEAD:project/sw/pi_setup' }
$models = Join-Path $repo 'project\learning\models'
$names = @('policy_A.npz', 'policy_C.npz')
if (Test-Path (Join-Path $models 'policy_C_real.npz')) { $names += 'policy_C_real.npz' }
Invoke-Native 'pack policies' { & "$env:SystemRoot\System32\tar.exe" -cf "$out\policies.tar" -C $models $names }
"packed commit $commit, policies: $($names -join ', ')"
Get-ChildItem $out | Select-Object Name, Length | Format-Table -AutoSize | Out-String
if ($PackOnly) { "PackOnly: files are in $out"; exit 0 }

Invoke-Native 'connect' { ssh -o BatchMode=yes -o ConnectTimeout=8 $PiHost 'rm -rf ~/deploy && mkdir -p ~/deploy/ros ~/deploy/policies ~/deploy/pi_setup' }
Invoke-Native 'copy'    { scp -q -o BatchMode=yes "$out\ros.tar" "$out\pi_setup.tar" "$out\policies.tar" "${PiHost}:deploy/" }
Invoke-Native 'build on Pi' { ssh -o BatchMode=yes $PiHost "cd ~/deploy && tar -xf ros.tar -C ros && tar -xf pi_setup.tar -C pi_setup && tar -xf policies.tar -C policies && echo $commit > COMMIT && bash pi_setup/pi_deploy_remote.sh" }
