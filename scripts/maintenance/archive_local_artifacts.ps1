[CmdletBinding()]
param(
    [switch]$Apply,
    [string]$ArchiveParent = ""
)

$ErrorActionPreference = "Stop"
$repoRoot = git rev-parse --show-toplevel 2>$null
if (-not $repoRoot) {
    throw "Run this script from inside a Git repository."
}
$repoRoot = (Resolve-Path $repoRoot).Path
if (-not $ArchiveParent) {
    $ArchiveParent = Split-Path -Parent $repoRoot
}
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$archiveRoot = Join-Path $ArchiveParent ("SPEC-TAC-TOOL-local-archive-" + $stamp)

# Narrow allow-list: known patch/support residue from prior maintenance tasks.
$rootFiles = @(
    "GOVERNANCE_EVAL_PATCH_README.txt",
    "OPENROUTER_SUPPORT_PATCH_README.txt",
    "PATCH_INSTRUCTIONS.txt",
    "PATCH_README.txt",
    "README.txt",
    "README_B3_PLAN_SCHEMA_FIX.txt",
    "SPEC_TAC_P6_TIMESTAMP_FIX_20261206.zip",
    "bject Name, Length"
)
$rootDirectories = @(
    "master_evidence_builder_tmp",
    "p6_timestamp_fix_tmp"
)

$candidates = New-Object System.Collections.Generic.List[string]
foreach ($name in $rootFiles) {
    $path = Join-Path $repoRoot $name
    if (Test-Path -LiteralPath $path) { $candidates.Add($path) }
}
foreach ($name in $rootDirectories) {
    $path = Join-Path $repoRoot $name
    if (Test-Path -LiteralPath $path -PathType Container) { $candidates.Add($path) }
}

# Timestamped backups are moved to the archive, never permanently deleted.
$backupFiles = Get-ChildItem -LiteralPath $repoRoot -Recurse -File -Force -Filter "*.bak_*" |
    Where-Object {
        $_.FullName -notmatch '[\\/](\.git|\.venv|venv|__pycache__)[\\/]'
    }
foreach ($item in $backupFiles) { $candidates.Add($item.FullName) }
$candidates = @($candidates | Sort-Object -Unique)

Write-Host "Repository: $repoRoot"
Write-Host "Archive target: $archiveRoot"
Write-Host "Candidate items: $($candidates.Count)"
foreach ($path in $candidates) { Write-Host "  $path" }

if (-not $Apply) {
    Write-Host "`nPREVIEW ONLY. No files have been moved. Re-run with -Apply to archive the listed items."
    exit 0
}

if (Test-Path -LiteralPath $archiveRoot) {
    throw "Archive directory already exists: $archiveRoot"
}
New-Item -ItemType Directory -Path $archiveRoot | Out-Null

# Preserve a pre-cleanup snapshot and separate staged/unstaged tracked-file diffs.
$utf8NoBom = [System.Text.UTF8Encoding]::new($false)
$statusPath = Join-Path $archiveRoot "git-status-before.txt"
$unstagedDiffPath = Join-Path $archiveRoot "tracked-unstaged-changes.patch"
$stagedDiffPath = Join-Path $archiveRoot "tracked-staged-changes.patch"
$statusText = [string]::Join([Environment]::NewLine, @(git -C $repoRoot status --short --branch))
$unstagedDiff = [string]::Join([Environment]::NewLine, @(git -C $repoRoot diff --binary))
$stagedDiff = [string]::Join([Environment]::NewLine, @(git -C $repoRoot diff --cached --binary))
[System.IO.File]::WriteAllText($statusPath, $statusText, $utf8NoBom)
[System.IO.File]::WriteAllText($unstagedDiffPath, $unstagedDiff, $utf8NoBom)
[System.IO.File]::WriteAllText($stagedDiffPath, $stagedDiff, $utf8NoBom)

$manifest = New-Object System.Collections.Generic.List[object]
foreach ($source in $candidates) {
    $relative = $source.Substring($repoRoot.Length).TrimStart('\','/')
    $destination = Join-Path (Join-Path $archiveRoot "items") $relative
    $parent = Split-Path -Parent $destination
    New-Item -ItemType Directory -Force -Path $parent | Out-Null
    Move-Item -LiteralPath $source -Destination $destination
    $manifest.Add([pscustomobject]@{ source = $relative; archived_to = $destination })
}
$manifest | ConvertTo-Json -Depth 4 | Out-File -LiteralPath (Join-Path $archiveRoot "archive-manifest.json") -Encoding utf8
Write-Host "`nArchived $($manifest.Count) items. Nothing was permanently deleted."
Write-Host "Tracked source edits were not reset or modified. Review: $archiveRoot"
