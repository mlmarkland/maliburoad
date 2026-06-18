# Malibu Road — hardened git workspace report for bootstrap / handoff.
# Usage: pwsh scripts/git-workspace-status.ps1 [-Json]

param([switch]$Json)

$repo = if ($env:MALIBUROAD_REPO) { $env:MALIBUROAD_REPO } else { (git rev-parse --show-toplevel 2>$null) }
if (-not $repo) {
    Write-Error "Not inside a git repository."
    exit 1
}

Set-Location $repo

function Get-GitInt($cmd) {
    $v = git $cmd 2>$null
    if ($LASTEXITCODE -ne 0 -or -not $v) { return 0 }
    return [int]$v
}

$branch = (git branch --show-current 2>$null).Trim()
$head = (git rev-parse HEAD 2>$null).Trim()
$subject = (git log -1 --format=%s 2>$null).Trim()
$upstream = (git rev-parse --abbrev-ref --symbolic-full-name '@{u}' 2>$null).Trim()
$ahead = 0
$behind = 0
if ($upstream) {
    $ahead = Get-GitInt @('rev-list', '--count', "$upstream..HEAD")
    $behind = Get-GitInt @('rev-list', '--count', "HEAD..$upstream")
}

$porcelain = @(git status --porcelain=v1 2>$null)
$modifiedTracked = @()
$stagedTracked = @()
$untracked = @()
$ignoredUntracked = @()

foreach ($line in $porcelain) {
    if ($line.Length -lt 4) { continue }
    $code = $line.Substring(0, 2)
    $path = $line.Substring(3).Trim('"')
    if ($code -eq '??') {
        if (git check-ignore -q $path 2>$null) { $ignoredUntracked += $path }
        else { $untracked += $path }
        continue
    }
    if ($code[0] -ne ' ') { $stagedTracked += $path }
    if ($code[1] -ne ' ') { $modifiedTracked += $path }
}

$modifiedTracked = $modifiedTracked | Select-Object -Unique
$stagedTracked = $stagedTracked | Select-Object -Unique
$untracked = $untracked | Select-Object -Unique
$ignoredUntracked = $ignoredUntracked | Select-Object -Unique

$report = [ordered]@{
    repo           = $repo
    branch         = $branch
    head           = $head
    subject        = $subject
    upstream       = $upstream
    ahead          = $ahead
    behind         = $behind
    clean          = ($porcelain.Count -eq 0)
    staged         = $stagedTracked
    modified       = $modifiedTracked
    untracked      = $untracked
    ignoredUntracked = $ignoredUntracked
}

if ($Json) {
    $report | ConvertTo-Json -Depth 6
    exit 0
}

Write-Output "repo: $repo"
Write-Output "branch: $branch ($ahead ahead, $behind behind $(if ($upstream) { $upstream } else { 'no upstream' }))"
Write-Output "head: $head — $subject"

if ($report.clean) {
    Write-Output "working tree: clean"
    exit 0
}

if ($stagedTracked.Count) {
    Write-Output "staged ($($stagedTracked.Count)):"
    $stagedTracked | ForEach-Object { Write-Output "  + $_" }
}
if ($modifiedTracked.Count) {
    Write-Output "modified tracked ($($modifiedTracked.Count)):"
    $modifiedTracked | ForEach-Object { Write-Output "  M $_" }
}
if ($untracked.Count) {
    Write-Output "untracked ($($untracked.Count)):"
    $untracked | ForEach-Object { Write-Output "  ? $_" }
}
if ($ignoredUntracked.Count) {
    Write-Output "untracked ignored ($($ignoredUntracked.Count)) — hidden from default status"
}

if (-not $stagedTracked.Count -and -not $modifiedTracked.Count -and $untracked.Count) {
    Write-Output "summary: untracked only — no staged or modified tracked files"
}