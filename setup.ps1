# Run in Windows PowerShell 5.1+ from any directory.
# Installs dependencies, starts isolated containers, creates schema, seeds demo data.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Assert-Success([string]$Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step failed (exit $LASTEXITCODE)." }
}

if (-not (Test-Path '.venv\Scripts\python.exe')) {
    py -3.12 -m venv .venv
    Assert-Success 'Virtual environment'
}
$Python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
& $Python -m pip install -r requirements-dev.txt
Assert-Success 'Dependency install'
& $Python -m scripts.init_env
Assert-Success 'Environment configuration'
docker compose up -d --wait
Assert-Success 'Docker services'
& $Python -m alembic upgrade head
Assert-Success 'Database initialization'
& $Python -m scripts.seed_database --demo
Assert-Success 'Database seeding'
& $Python -m scripts.check_database
Assert-Success 'Database verification'
& $Python -m scripts.check_environment
Assert-Success 'Environment verification'
if (-not (Test-Path 'frontend\dist\index.html')) {
    Push-Location frontend
    try {
        npm ci
        Assert-Success 'Frontend dependencies'
        npm run build
        Assert-Success 'Frontend build'
    } finally { Pop-Location }
}
Write-Host 'Setup complete. Start the backend with .\start.ps1' -ForegroundColor Green
