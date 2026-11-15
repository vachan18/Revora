<#
==============================================================================
REVORA UAT Deployment Orchestration Script (PowerShell)
Cycle 1: Automated Staging Environment Deployment & Verification
==============================================================================
#>
param (
    [string]$EnvFile = ".env.uat",
    [string]$ComposeFile = "infrastructure/docker-compose.uat.yml"
)

$ErrorActionPreference = "Stop"

Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host " Starting REVORA UAT Deployment" -ForegroundColor Cyan
Write-Host " Configuration file: $EnvFile" -ForegroundColor Cyan
Write-Host " Compose file:       $ComposeFile" -ForegroundColor Cyan
Write-Host " Timestamp:          $((Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ'))" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan

# 1. Pre-flight Environment Secret Verification
if (-not (Test-Path $EnvFile)) {
    Write-Error "Environment configuration file '$EnvFile' not found. Please create '$EnvFile' with required secrets."
    exit 1
}

Write-Host "[1/5] Validating required environment secrets in $EnvFile..." -ForegroundColor Yellow

$envContent = Get-Content $EnvFile
$requiredVars = @("UAT_POSTGRES_PASSWORD", "UAT_REDIS_PASSWORD", "UAT_SECRET_KEY")

foreach ($var in $requiredVars) {
    $match = $envContent | Where-Object { $_ -match "^$var=(.+)" }
    if (-not $match) {
        Write-Error "Required environment variable '$var' is missing or empty in $EnvFile."
        exit 1
    }
}
Write-Host "  ✓ Required environment secrets validated." -ForegroundColor Green

# 2. Check Docker availability
Write-Host "[2/5] Checking Docker and Docker Compose availability..." -ForegroundColor Yellow
$dockerCmd = Get-Command docker -ErrorAction SilentlyContinue
if (-not $dockerCmd) {
    Write-Error "'docker' command is not available in PATH."
    exit 1
}
Write-Host "  ✓ Docker engine verified." -ForegroundColor Green

# 3. Build & Pull Container Images
Write-Host "[3/5] Building and updating container images..." -ForegroundColor Yellow
docker compose -f $ComposeFile --env-file $EnvFile build
Write-Host "  ✓ Container build completed." -ForegroundColor Green

# 4. Deploy Services
Write-Host "[4/5] Launching UAT services..." -ForegroundColor Yellow
docker compose -f $ComposeFile --env-file $EnvFile up -d --remove-orphans
Write-Host "  ✓ Services launched. Waiting for container health probes..." -ForegroundColor Green

Start-Sleep -Seconds 10
docker compose -f $ComposeFile ps

# 5. Execute Post-Deployment Smoke Verification
Write-Host "[5/5] Running post-deployment smoke tests..." -ForegroundColor Yellow
python infrastructure/scripts/smoke-test-uat.py --target "http://localhost"

Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host " REVORA UAT Deployment & Verification Completed Successfully!" -ForegroundColor Green
Write-Host "======================================================================" -ForegroundColor Cyan
