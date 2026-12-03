# Bac2 English - start the trial: API server + public tunnel + Expo, and put the tunnel URL in App.tsx
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $here

function Test-Port($p) { return [bool](Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue) }

# 1) API server on the first free port from 8000
$port = 8000
while ((Test-Port $port) -and $port -lt 8010) { $port++ }
Write-Host "Starting the API server on port $port ..."
Start-Process cmd -ArgumentList '/k', "title Bac2 API server && cd /d `"$here`" && uvicorn main:app --host 127.0.0.1 --port $port"

$ok = $false
for ($i = 0; $i -lt 40 -and -not $ok; $i++) {
  Start-Sleep -Seconds 1
  try { $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 "http://127.0.0.1:$port/health"; if ($r.StatusCode -eq 200) { $ok = $true } } catch {}
}
if (-not $ok) { Write-Host "The API server did not start. Look at the 'Bac2 API server' window for the error."; Read-Host 'Press Enter to close'; exit 1 }
Write-Host "API server OK: http://127.0.0.1:$port/health"

# 2) Public HTTPS tunnel (cloudflared quick tunnel)
$log = Join-Path $here 'tunnel.log'
if (Test-Path $log) { Remove-Item $log -Force }
Write-Host 'Starting the tunnel ...'
try { Start-Process cloudflared -ArgumentList 'tunnel', '--url', "http://127.0.0.1:$port", '--logfile', "`"$log`"" }
catch { Write-Host 'cloudflared was not found. Install it with: winget install --id Cloudflare.cloudflared'; Read-Host 'Press Enter to close'; exit 1 }
$url = $null
for ($i = 0; $i -lt 60 -and -not $url; $i++) {
  Start-Sleep -Seconds 1
  if (Test-Path $log) {
    $m = Select-String -Path $log -Pattern 'https://[a-z0-9-]+\.trycloudflare\.com' -ErrorAction SilentlyContinue | Select-Object -Last 1
    if ($m) { $url = $m.Matches[0].Value }
  }
}
if (-not $url) { Write-Host 'No tunnel link found. Is cloudflared installed?'; Read-Host 'Press Enter to close'; exit 1 }
Set-Content -Path (Join-Path $here 'tunnel_url.txt') -Value $url -Encoding ASCII
Write-Host "Tunnel link: $url"

# 3) Put the link in the app (UTF-8 without BOM)
$app = Join-Path $here 'bac2-app-v58\App.tsx'
$text = [System.IO.File]::ReadAllText($app, [System.Text.Encoding]::UTF8)
$text = [regex]::Replace($text, "export const API_URL = '[^']*';", "export const API_URL = '$url';")
[System.IO.File]::WriteAllText($app, $text, (New-Object System.Text.UTF8Encoding($false)))
Write-Host 'App.tsx updated with the tunnel link.'

# 4) Expo (only if it is not already running)
if (-not (Test-Port 8081)) {
  Write-Host 'Starting Expo ... scan the QR code in the Expo window with your iPhone camera.'
  Start-Process cmd -ArgumentList '/k', "title Expo && cd /d `"$here\bac2-app-v58`" && npx expo start"
} else {
  Write-Host 'Expo is already running: the app on your phone reloads by itself.'
}
Write-Host ''
Write-Host 'Done. Keep the server, tunnel and Expo windows open while you test.'
Read-Host 'Press Enter to close this window'
