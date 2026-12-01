param(
    [switch]$InitializeOnly,
    [switch]$Reload
)

$ErrorActionPreference = "Stop"

$projectRoot = $PSScriptRoot
$envFile = Join-Path $projectRoot ".env"
$legacyEnvFile = Join-Path $projectRoot "backend\.env"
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
$configuredEncryptionKey = $null
$encryptionKeyLineCount = 0
foreach ($line in $existingLines) {
    if ($line -match '^\s*(?:export\s+)?AUTH_JWT_SECRET\s*=\s*(.*?)\s*$') {
        $secretLineCount++
        $configuredSecret = $Matches[1].Trim().Trim('"').Trim("'")
    }
    elseif ($line -match '^\s*(?:export\s+)?PLATFORM_CONFIG_ENCRYPTION_KEY\s*=\s*(.*?)\s*$') {
        $encryptionKeyLineCount++
        $configuredEncryptionKey = $Matches[1].Trim().Trim('"').Trim("'")
    }
    else {
        $otherLines.Add($line)
    }
}

# Older local runs loaded the provider-encryption key from backend/.env.
# Keep that value as a one-way decryption fallback while new saves use the
# persistent project-root key. The fallback is never printed or written to the
# frontend.
$previousEncryptionKey = $null
if (Test-Path -LiteralPath $legacyEnvFile -PathType Leaf) {
    foreach ($line in @(Get-Content -LiteralPath $legacyEnvFile)) {
        if ($line -match '^\s*(?:export\s+)?PLATFORM_CONFIG_ENCRYPTION_KEY\s*=\s*(.*?)\s*$') {
            $previousEncryptionKey = $Matches[1].Trim().Trim('"').Trim("'")
            break
        }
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

$needsNewEncryptionKey = [string]::IsNullOrWhiteSpace($configuredEncryptionKey) -or
    $configuredEncryptionKey -notmatch '^[A-Za-z0-9_-]{43}=$'

if ($needsNewEncryptionKey) {
    $encryptionBytes = New-Object byte[] 32
    $encryptionGenerator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $encryptionGenerator.GetBytes($encryptionBytes)
        $configuredEncryptionKey = [Convert]::ToBase64String($encryptionBytes).Replace('+', '-').Replace('/', '_')
    }
    finally {
        $encryptionGenerator.Dispose()
        [System.Array]::Clear($encryptionBytes, 0, $encryptionBytes.Length)
    }
}

$normalizedLines = @($otherLines.ToArray()) +
    "AUTH_JWT_SECRET=$configuredSecret" +
    "PLATFORM_CONFIG_ENCRYPTION_KEY=$configuredEncryptionKey"
if ($needsNewSecret -or $secretLineCount -ne 1 -or
    $needsNewEncryptionKey -or $encryptionKeyLineCount -ne 1) {
    $utf8WithoutBom = [System.Text.UTF8Encoding]::new($false)
    [System.IO.File]::WriteAllLines($envFile, [string[]]$normalizedLines, $utf8WithoutBom)
}

$env:PYTHONPATH = Join-Path $projectRoot "backend"
# Use the persistent project-local key, overriding stale values inherited from
# an account-creation shell or another API process.
$env:AUTH_JWT_SECRET = $configuredSecret
$env:PLATFORM_CONFIG_ENCRYPTION_KEY = $configuredEncryptionKey
$env:PLATFORM_CONFIG_ENCRYPTION_KEY_PREVIOUS = $previousEncryptionKey
$configuredSecret = $null
$configuredEncryptionKey = $null
$previousEncryptionKey = $null

if ($InitializeOnly) {
    Write-Host "Local SupplyShield environment initialized in the ignored .env file."
    exit 0
}

Set-Location $projectRoot
Write-Host "Starting SupplyShield API on http://127.0.0.1:8001"
Write-Host "JWT and provider-encryption keys loaded from the ignored project-local .env file."
$uvicornArguments = @(
    "-m", "uvicorn", "app.main:app",
    "--host", "127.0.0.1",
    "--port", "8001"
)

if ($Reload) {
    $uvicornArguments += "--reload"
    Write-Host "Reload mode enabled. If the Windows reloader cannot spawn, restart without -Reload."
}

& $python @uvicornArguments
exit $LASTEXITCODE
