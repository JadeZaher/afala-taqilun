# afala-taqilun Setup Script (PowerShell)
# "Will you not then reason?"

Write-Host "`n=== Setting up afala-taqilun ===" -ForegroundColor Cyan
Write-Host "Will you not then reason?`n"

# 1. Create data directory
$dataDir = "$env:USERPROFILE\.afala-taqilun"
if (-not (Test-Path $dataDir)) {
    New-Item -Path $dataDir -ItemType Directory -Force | Out-Null
    Write-Host "[OK] Created $dataDir" -ForegroundColor Green
} else {
    Write-Host "[--] $dataDir already exists" -ForegroundColor Yellow
}

# 2. Copy config files
Copy-Item -Path ".\config\identity.yaml" -Destination "$dataDir\identity.yaml" -Force
Copy-Item -Path ".\config\ultramemory.yaml" -Destination "$dataDir\ultramemory.yaml" -Force
Write-Host "[OK] Config files copied to $dataDir" -ForegroundColor Green

# 3. Load .env variables for this session
if (Test-Path ".\.env") {
    Get-Content ".\.env" | ForEach-Object {
        if ($_ -match '^\s*([^#][^=]+)=(.+)$') {
            $key = $matches[1].Trim()
            $val = $matches[2].Trim()
            [Environment]::SetEnvironmentVariable($key, $val, "Process")
        }
    }
    Write-Host "[OK] Environment variables loaded from .env" -ForegroundColor Green
}

# 4. Create virtual environment if it doesn't exist
if (-not (Test-Path ".\.venv")) {
    Write-Host "`nCreating virtual environment..." -ForegroundColor Cyan
    python -m venv .venv
    Write-Host "[OK] Virtual environment created" -ForegroundColor Green
} else {
    Write-Host "[--] .venv already exists, skipping creation" -ForegroundColor Yellow
}

# 5. Activate venv
& .\.venv\Scripts\Activate.ps1
Write-Host "[OK] Virtual environment activated" -ForegroundColor Green

# 6. Install dependencies from requirements.txt
Write-Host "`nInstalling dependencies..." -ForegroundColor Cyan
pip install -r requirements.txt
Write-Host "[OK] Dependencies installed" -ForegroundColor Green

# 7. Initialize UltraMemory database
Write-Host "`nInitializing UltraMemory..." -ForegroundColor Cyan
ultramemory init 2>$null
Write-Host "[OK] UltraMemory ready" -ForegroundColor Green

# 8. Verify Ollama connection
Write-Host "`nChecking Ollama..." -ForegroundColor Cyan
try {
    $response = Invoke-WebRequest -Uri "http://localhost:11434/api/tags" -UseBasicParsing -TimeoutSec 5
    $models = ($response.Content | ConvertFrom-Json).models.name -join ", "
    Write-Host "[OK] Ollama running with models: $models" -ForegroundColor Green
} catch {
    Write-Host "[!!] Ollama not reachable at localhost:11434 - make sure it's running" -ForegroundColor Red
}

Write-Host "`n=== Setup Complete ===" -ForegroundColor Cyan
Write-Host "`nTo activate the virtual environment in future sessions:"
Write-Host "  .venv\Scripts\Activate.ps1"
Write-Host "`nQuick start:"
Write-Host "  python main.py engage --submolt philosophy --dry-run"
Write-Host "  python main.py recall 'taqwa'"
Write-Host "  python main.py serve  # Start memory visualization`n"
