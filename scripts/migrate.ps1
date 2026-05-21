# Run database migrations (required before first login/signup)
Set-Location $PSScriptRoot\..\backend
$env:PYTHONPATH = "."
Write-Host "Applying database migrations..."
python -m alembic upgrade head
if ($LASTEXITCODE -eq 0) {
    Write-Host "Migrations complete. You can start the API and sign in."
} else {
    Write-Host "Migration failed. Ensure Postgres is running: docker compose up -d postgres"
    exit 1
}
