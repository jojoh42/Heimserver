# Nemotron 3.5 Lightning 30B-A3B lokal unter Windows testen (AMD- oder NVIDIA-Karte über Vulkan).
#
# Lädt llama.cpp (Vulkan-Build) und das Modell, startet den Server, lässt secbench laufen und
# beendet den Server wieder. Alles landet in einem Arbeitsordner, nichts wird installiert.
#
# Aufruf aus dem Ordner secbench\windows (PowerShell; Datei bleibt UTF-8 mit BOM, sonst liest PowerShell 5.1 Umlaute falsch):
#   powershell -ExecutionPolicy Bypass -File .\lightning-test.ps1
# Optionen:
#   -Quant UD-Q4_K_M     Modellvariante (UD-Q3_K_XL bei wenig Speicher, UD-Q5_K_M bei viel)
#   -CpuMoe 16           Schichten, deren Experten im RAM liegen (VRAM voll? -> höher; frei? -> niedriger)
#   -Split all           all | train | test (test = nur die 21 zurückgehaltenen Aufgaben)
#   -WorkDir C:\ki-test  Arbeitsordner (braucht ~30 GB frei)
#
# Die Aufgaben sind synthetisch; es geht kein Code ins Internet, nur die Downloads.

param(
    [string]$Quant = "UD-Q4_K_M",
    [int]$CpuMoe = 16,
    [int]$Ctx = 32768,
    [string]$Split = "all",
    [string]$WorkDir = "$env:USERPROFILE\ki-test",
    [int]$Port = 8085
)

$ErrorActionPreference = "Stop"
$SecbenchDir = Resolve-Path (Join-Path $PSScriptRoot "..")
New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null

# 1. llama.cpp (neuester Vulkan-Build für Windows)
$LlamaDir = Join-Path $WorkDir "llama.cpp"
$Server = Get-ChildItem -Path $LlamaDir -Recurse -Filter "llama-server.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $Server) {
    Write-Host "Lade llama.cpp (Vulkan) ..."
    # Nicht jedes Release hat Windows-Builds: das neueste mit Vulkan-Build aus den letzten 30 nehmen.
    $releases = Invoke-RestMethod "https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=30" -Headers @{ "User-Agent" = "secbench" }
    $asset = $null
    foreach ($rel in $releases) {
        $asset = $rel.assets | Where-Object { $_.name -match "bin-win-vulkan-x64\.zip$" } | Select-Object -First 1
        if ($asset) { break }
    }
    if (-not $asset) { throw "Kein Vulkan-Build für Windows in den letzten 30 llama.cpp-Releases gefunden." }
    $zip = Join-Path $WorkDir $asset.name
    curl.exe -L --fail -o $zip $asset.browser_download_url
    Expand-Archive -Path $zip -DestinationPath $LlamaDir -Force
    $Server = Get-ChildItem -Path $LlamaDir -Recurse -Filter "llama-server.exe" | Select-Object -First 1
    Write-Host "llama.cpp $($rel.tag_name) bereit."
}

# 2. Modell (setzt einen abgebrochenen Download fort)
$ModelName = "NVIDIA-Nemotron-3.5-Lightning-30B-A3B-$Quant.gguf"
$Model = Join-Path $WorkDir $ModelName
$Url = "https://huggingface.co/unsloth/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-GGUF/resolve/main/$ModelName"
Write-Host "Lade/prüfe Modell $ModelName (etwa 19-30 GB) ..."
curl.exe -L --fail -C - -o $Model $Url
if ($LASTEXITCODE -ne 0 -and $LASTEXITCODE -ne 33) { throw "Download fehlgeschlagen (curl $LASTEXITCODE)." }

# 3. secbench in eigener Python-Umgebung
$Venv = Join-Path $WorkDir "venv"
if (-not (Test-Path (Join-Path $Venv "Scripts\secbench.exe"))) {
    Write-Host "Richte secbench ein ..."
    python -m venv $Venv
    & (Join-Path $Venv "Scripts\python.exe") -m pip install --quiet -e $SecbenchDir
}
$Secbench = Join-Path $Venv "Scripts\secbench.exe"

# 4. Server starten und warten, bis er bereit ist
$Log = Join-Path $WorkDir "llama-server.log"
$args = @("-m", $Model, "-ngl", "99", "--n-cpu-moe", "$CpuMoe", "-c", "$Ctx", "--jinja",
          "--host", "127.0.0.1", "--port", "$Port")
Write-Host "Starte llama-server (--n-cpu-moe $CpuMoe, Kontext $Ctx) ..."
$proc = Start-Process -FilePath $Server.FullName -ArgumentList $args -PassThru -NoNewWindow `
    -RedirectStandardError $Log -RedirectStandardOutput "$Log.out"
try {
    $ready = $false
    for ($i = 0; $i -lt 180; $i++) {
        Start-Sleep -Seconds 5
        if ($proc.HasExited) { throw "llama-server ist beendet – siehe $Log (zu wenig Speicher? -CpuMoe erhöhen)." }
        try { if ((Invoke-RestMethod "http://127.0.0.1:$Port/health").status -eq "ok") { $ready = $true; break } } catch {}
    }
    if (-not $ready) { throw "llama-server wurde nicht bereit – siehe $Log." }
    Get-Content $Log | Select-String -Pattern "Vulkan|offloaded|model buffer size|KV" | Select-Object -Last 8

    # 5. Test
    $Out = Join-Path $WorkDir "results"
    $label = "lightning $Quant windows"
    & $Secbench run --base-url "http://127.0.0.1:$Port/v1" --model "lightning-$Quant" `
        --split $Split --max-tokens 16000 --prompt v5 --cwe-list --cwe-fix --label $label --out $Out
    Write-Host ""
    Write-Host "Fertig. Ergebnisdatei(en) in $Out"
    Write-Host "Vergleich (NVIDIA-API, volle Genauigkeit): gesamt 0,875 · zurückgehalten 0,919 · SAP 0,893"
}
finally {
    if (-not $proc.HasExited) { Stop-Process -Id $proc.Id -Force }
}
