$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$examplePath = Join-Path $repoRoot ".env.example"
$envPath = Join-Path $repoRoot ".env"

if (-not (Test-Path $examplePath)) {
    throw "Missing .env.example at $examplePath"
}

if (-not (Test-Path $envPath)) {
    Copy-Item $examplePath $envPath
}

function New-RandomSecret {
    param([int]$ByteCount = 32)

    $bytes = New-Object byte[] $ByteCount
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $rng.GetBytes($bytes)
    }
    finally {
        $rng.Dispose()
    }
    return [System.BitConverter]::ToString($bytes).Replace("-", "").ToLowerInvariant()
}

$lines = Get-Content $envPath
$defaults = @{
    "POSTGRES_USER" = "ai_rxos";
    "POSTGRES_DB" = "ai_rxos";
    "POSTGRES_ADMIN_USER" = "ai_rxos";
    "POSTGRES_APP_USER" = "ai_rxos_app";
    "NEO4J_USER" = "neo4j";
    "OPENSEARCH_USER" = "admin";
}

$existing = @{}
foreach ($line in $lines) {
    if ($line -match '^\s*([^#=]+?)\s*=\s*(.*)\s*$') {
        $existing[$matches[1].Trim()] = $matches[2].Trim()
    }
}

foreach ($key in $defaults.Keys) {
    if (-not $existing.ContainsKey($key) -or [string]::IsNullOrWhiteSpace($existing[$key])) {
        $existing[$key] = $defaults[$key]
    }
}

$secretKeys = @(
    "POSTGRES_PASSWORD",
    "POSTGRES_APP_PASSWORD",
    "NEO4J_PASSWORD",
    "REDIS_PASSWORD",
    "OPENSEARCH_PASSWORD",
    "JWT_SECRET",
    "BETTER_AUTH_SECRET",
    "LLM_WIKI_API_KEY",
    "SEARCH_INTERNAL_TOKEN"
)
foreach ($key in $secretKeys) {
    if (-not $existing.ContainsKey($key) -or [string]::IsNullOrWhiteSpace($existing[$key])) {
        $existing[$key] = New-RandomSecret
    }
}

if (-not $existing.ContainsKey("POSTGRES_ADMIN_PASSWORD") -or [string]::IsNullOrWhiteSpace($existing["POSTGRES_ADMIN_PASSWORD"])) {
    if ($existing["POSTGRES_ADMIN_USER"] -eq $existing["POSTGRES_USER"]) {
        $existing["POSTGRES_ADMIN_PASSWORD"] = $existing["POSTGRES_PASSWORD"]
    }
    else {
        $existing["POSTGRES_ADMIN_PASSWORD"] = New-RandomSecret
    }
}

$db = [uri]::EscapeDataString($existing["POSTGRES_DB"])
$adminUser = [uri]::EscapeDataString($existing["POSTGRES_ADMIN_USER"])
$adminPassword = [uri]::EscapeDataString($existing["POSTGRES_ADMIN_PASSWORD"])
$appUser = [uri]::EscapeDataString($existing["POSTGRES_APP_USER"])
$appPassword = [uri]::EscapeDataString($existing["POSTGRES_APP_PASSWORD"])
$redisPassword = [uri]::EscapeDataString($existing["REDIS_PASSWORD"])
$databaseUrls = @{
    "DATABASE_URL" = "postgresql://${appUser}:${appPassword}@postgres:5432/${db}";
    "LITERATURE_DATABASE_URL" = "postgresql://${appUser}:${appPassword}@postgres:5432/${db}";
    "LITERATURE_MIGRATION_DATABASE_URL" = "postgresql://${adminUser}:${adminPassword}@postgres:5432/${db}";
    "AUTH_MIGRATION_DATABASE_URL" = "postgresql://${adminUser}:${adminPassword}@postgres:5432/${db}";
    "REDIS_URL" = "redis://:${redisPassword}@redis:6379/0";
}
foreach ($key in $databaseUrls.Keys) {
    if (-not $existing.ContainsKey($key) -or [string]::IsNullOrWhiteSpace($existing[$key])) {
        $existing[$key] = $databaseUrls[$key]
    }
}

if ($existing["REDIS_URL"] -match '^redis://(?:[^@/]+@)?redis(?::6379)?/') {
    $existing["REDIS_URL"] = $databaseUrls["REDIS_URL"]
}

$orderedKeys = @("POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_ADMIN_USER", "POSTGRES_ADMIN_PASSWORD", "POSTGRES_APP_USER", "POSTGRES_APP_PASSWORD", "DATABASE_URL", "REDIS_PASSWORD", "REDIS_URL", "SEARCH_INTERNAL_TOKEN")
$updatedLines = @()
foreach ($key in $orderedKeys) {
    if ($existing.ContainsKey($key)) {
        $updatedLines += "$key=$($existing[$key])"
        $existing.Remove($key)
    }
}

foreach ($key in ($existing.Keys | Sort-Object)) {
    $updatedLines += "$key=$($existing[$key])"
}

$updatedLines | Set-Content $envPath -Encoding UTF8

Write-Host "Local .env bootstrap complete; missing credentials were generated locally without replacing existing values."
