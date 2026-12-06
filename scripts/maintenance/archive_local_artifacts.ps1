[CmdletBinding()]
param(
    [switch]$Apply,
    [string]$ArchiveParent = ""
)

$ErrorActionPreference = "Stop"
$repoRoot = git rev-parse --show-toplevel 2>$null
if (-not $repoRoot) { throw "Run this script from inside a Git repository." }
$repoRoot = (Resolve-Path $repoRoot).Path
if (-not $ArchiveParent) { $ArchiveParent = Split-Path -Parent $repoRoot }

$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$archiveRoot = Join-Path $ArchiveParent ("SPEC-TAC-TOOL-local-archive-" + $stamp)
$separatorChars = [char[]]@([char]92, [char]47)

# Explicit allow-list of known root-level patch/support residue.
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
$rootDirectories = @("master_evidence_builder_tmp", "p6_timestamp_fix_tmp")

$candidates = New-Object System.Collections.Generic.List[string]
foreach ($name in $rootFiles) {
    $path = Join-Path $repoRoot $name
    if (Test-Path -LiteralPath $path) { $candidates.Add($path) }
}
foreach ($name in $rootDirectories) {
    $path = Join-Path $repoRoot $name
    if (Test-Path -LiteralPath $path -PathType Container) { $candidates.Add($path) }
}

# Only inspect known source/test backup locations and archive untracked backups.
$trackedLookup = @{}
foreach ($trackedPath in @(git -C $repoRoot ls-files)) {
    if ($trackedPath) {
        $normalizedTrackedPath = $trackedPath.Trim().Replace([char]92, [char]47)
        $trackedLookup[$normalizedTrackedPath] = $true
    }
}
$backupRoots = @(
    (Join-Path $repoRoot "src/spec_tac_tool/evaluation"),
    (Join-Path $repoRoot "tests")
)
foreach ($backupRoot in $backupRoots) {
    if (-not (Test-Path -LiteralPath $backupRoot -PathType Container)) { continue }
    foreach ($item in (Get-ChildItem -LiteralPath $backupRoot -File -Force -Filter "*.bak_*")) {
        $relativeBackup = $item.FullName.Substring($repoRoot.Length).TrimStart($separatorChars).Replace([char]92, [char]47)
        if (-not $trackedLookup.ContainsKey($relativeBackup)) { $candidates.Add($item.FullName) }
    }
}
$candidates = @($candidates | Sort-Object -Unique)

Write-Host "Repository: $repoRoot"
Write-Host "Archive target: $archiveRoot"
Write-Host "Candidate items: $($candidates.Count)"
foreach ($path in $candidates) { Write-Host "  $path" }

if (-not $Apply) {
    Write-Host "`nPREVIEW ONLY. No files have been moved. Review the list, then rerun with -Apply."
    exit 0
}
if (Test-Path -LiteralPath $archiveRoot) { throw "Archive directory already exists: $archiveRoot" }
New-Item -ItemType Directory -Path $archiveRoot | Out-Null

# Snapshot status and tracked changes before moving incidental files.
$statusPath = Join-Path $archiveRoot "git-status-before.txt"
$unstagedDiffPath = Join-Path $archiveRoot "tracked-unstaged-changes.patch"
$stagedDiffPath = Join-Path $archiveRoot "tracked-staged-changes.patch"
git -C $repoRoot status --short --branch | Out-File -LiteralPath $statusPath -Encoding utf8
$utf8NoBom = [System.Text.UTF8Encoding]::new($false)
$unstagedDiff = [string]::Join([Environment]::NewLine, @(git -C $repoRoot diff --binary))
$stagedDiff = [string]::Join([Environment]::NewLine, @(git -C $repoRoot diff --cached --binary))
[System.IO.File]::WriteAllText($unstagedDiffPath, $unstagedDiff, $utf8NoBom)
[System.IO.File]::WriteAllText($stagedDiffPath, $stagedDiff, $utf8NoBom)

$manifest = New-Object System.Collections.Generic.List[object]
foreach ($source in $candidates) {
    $relative = $source.Substring($repoRoot.Length).TrimStart($separatorChars)
    $destination = Join-Path (Join-Path $archiveRoot "items") $relative
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $destination) | Out-Null
    Move-Item -LiteralPath $source -Destination $destination
    if (Test-Path -LiteralPath $destination -PathType Container) {
        $archivedFiles = @(Get-ChildItem -LiteralPath $destination -Recurse -File -Force)
        foreach ($archivedFile in $archivedFiles) {
            $archivedRelative = $archivedFile.FullName.Substring($archiveRoot.Length).TrimStart($separatorChars)
            $manifest.Add([pscustomobject]@{
                source = $relative
                archived_file = $archivedRelative
                sha256 = (Get-FileHash -LiteralPath $archivedFile.FullName -Algorithm SHA256).Hash
            })
        }
        if ($archivedFiles.Count -eq 0) {
            $manifest.Add([pscustomobject]@{ source = $relative; archived_to = $destination; sha256 = $null })
        }
    } else {
        $manifest.Add([pscustomobject]@{
            source = $relative
            archived_to = $destination
            sha256 = (Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash
        })
    }
}
$manifest | ConvertTo-Json -Depth 4 | Out-File -LiteralPath (Join-Path $archiveRoot "archive-manifest.json") -Encoding utf8
Write-Host "`nArchived $($manifest.Count) items. Nothing was permanently deleted."
Write-Host "Tracked source edits were not reset or modified. Review archive: $archiveRoot"
