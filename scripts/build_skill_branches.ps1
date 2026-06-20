#!/usr/bin/env pwsh
# Build standalone skill branches from monorepo subdirectories.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root

$skills = @("change-test-audit", "security-change-audit", "api-change-guide")
$staging = Join-Path $Root "_branch_staging"

if (-not (git rev-parse HEAD 2>$null)) {
    Write-Error "Commit main branch first."
}

foreach ($skill in $skills) {
    Write-Host "=== Building branch: $skill ==="
    $stage = Join-Path $staging $skill
    if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
    New-Item -ItemType Directory -Path $stage | Out-Null
    robocopy (Join-Path $Root $skill) $stage /E /NFL /NDL /NJH /NJS | Out-Null
    Copy-Item (Join-Path $Root ".gitignore") $stage -Force

    git checkout --orphan $skill 2>$null
    git rm -rf --cached . 2>$null | Out-Null
    Get-ChildItem -Force | Where-Object { $_.Name -ne ".git" } | Remove-Item -Recurse -Force
    robocopy $stage . /E /NFL /NDL /NJH /NJS | Out-Null
    git add -A
    git commit -m "Standalone skill package: $skill"
}

git checkout main
Write-Host "Done. Branches: $($skills -join ', ')"
