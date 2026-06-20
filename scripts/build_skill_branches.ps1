#!/usr/bin/env pwsh
# Build standalone skill branches from monorepo subdirectories.
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root

$skills = @("change-test-audit", "security-change-audit", "api-change-guide")
$staging = Join-Path $Root "_branch_staging"

if (-not (git rev-parse HEAD 2>$null)) {
    throw "Commit main branch first."
}

function Run-Git([string[]]$GitArgs) {
    $prev = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & git @GitArgs 2>&1 | Out-Null
    $code = $LASTEXITCODE
    $ErrorActionPreference = $prev
    return $code
}

foreach ($skill in $skills) {
    Write-Host "=== Building branch: $skill ==="
    $stage = Join-Path $staging $skill
    if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
    New-Item -ItemType Directory -Path $stage | Out-Null
    robocopy (Join-Path $Root $skill) $stage /E /NFL /NDL /NJH /NJS | Out-Null
    Copy-Item (Join-Path $Root ".gitignore") $stage -Force

    Run-Git @("checkout", "main") | Out-Null
    Run-Git @("branch", "-D", $skill) | Out-Null
    Run-Git @("checkout", "--orphan", $skill) | Out-Null
    Run-Git @("rm", "-rf", "--cached", ".") | Out-Null
    Get-ChildItem -Force | Where-Object { $_.Name -ne ".git" } | Remove-Item -Recurse -Force
    robocopy $stage . /E /NFL /NDL /NJH /NJS | Out-Null
    Run-Git @("add", "-A") | Out-Null
    Run-Git @("commit", "-m", "Standalone skill package: $skill") | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Commit failed for branch $skill" }
}

Run-Git @("checkout", "main") | Out-Null
if (Test-Path $staging) { Remove-Item $staging -Recurse -Force }
Write-Host "Done. Branches: $($skills -join ', ')"
