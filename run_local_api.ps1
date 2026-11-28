$ErrorActionPreference = "Stop"

$projectRoot = $PSScriptRoot
$envFile = Join-Path $projectRoot ".env"
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw "The project virtualenv was not found at $python."
}

$existingLines = @()
if (Test-Path -LiteralPath $envFile -PathType Leaf) {
    $existingLines = @(Get-Content -LiteralPath $envFile)
}

$otherLines = [System.Collections.Generic.List[string]]::new()
$configuredSecret = $null
$secretLineCount = 0
foreach ($line in $existingLines) {
    if ($line -match '^\s*(?:export\s+)?AUTH_JWT_SECRET\s*=\s*(.*?)\s*$') {
        $secretLineCount++
        $configuredSecret = $Matches[1].Trim().Trim('"').Trim("'")
    }
    else {
        $otherLines.Add($line)
    }
}

$needsNewSecret = [string]::IsNullOrWhiteSpace($configuredSecret) -or
    [System.Text.Encoding]::UTF8.GetByteCount($configuredSecret) -lt 32

if ($needsNewSecret) {
    $randomBytes = New-Object byte[] 48
    $randomGenerator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $randomGenerator.GetBytes($randomBytes)
        $configuredSecret = ([System.BitConverter]::ToString($randomBytes)).Replace("-", "").ToLowerInvariant()
    }
    finally {
        $randomGenerator.Dispose()
        [System.Array]::Clear($randomBytes, 0, $randomBytes.Length)
    }
}

$normalizedLines = @($otherLines.ToArray()) + "AUTH_JWT_SECRET=$configuredSecret"
if ($needsNewSecret -or $secretLineCount -ne 1) {
    $utf8WithoutBom = [System.Text.UTF8Encoding]::new($false)
    [System.IO.File]::WriteAllLines($envFile, [string[]]$normalizedLines, $utf8WithoutBom)
}

$env:PYTHONPATH = Join-Path $projectRoot "backend"
# Use the persistent project-local key, overriding stale values inherited from
# an account-creation shell or another API process.
$env:AUTH_JWT_SECRET = $configuredSecret
$configuredSecret = $null

Set-Location $projectRoot
Write-Host "Starting SupplyShield API on http://127.0.0.1:8001"
Write-Host "JWT signing key loaded from the ignored project-local .env file."
& $python -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
exit $LASTEXITCODE
