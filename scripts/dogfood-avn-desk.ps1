# Makato AVN Desk dogfood loop (agentic — not Principal click-path).
# Asserts FilmHealth + scene-054 presence against live green API.
# Exit 0 = pass. Exit 1 = fail. Safe to run in CI / swarm loops.
param(
    [string]$Profile = "markland-deploy",
    [string]$GreenAccount = "371397508650",
    [string]$Region = "us-east-1",
    [string]$ApiBase = "https://api.montgomerymarkland.com",
    [string]$OpsBase = "https://ops.montgomerymarkland.com",
    [string]$SecretId = "markland/operator/malibu-adapter-token",
    # CI: set MALIBU_OPERATOR_TOKEN (or -Token) to skip AWS assume / SM
    [string]$Token = $(if ($env:MALIBU_OPERATOR_TOKEN) { $env:MALIBU_OPERATOR_TOKEN } else { "" }),
    [string]$TenantId = "malibu_road",
    [string]$ProbeScene = "scene-054",
    [string]$ExpectFace = "Dorothy Crowder",
    [string]$ExpectVoice = "Raymond Forrester",
    [double]$MinBindPct = 80.0,
    [int]$MinEnroll = 1
)

$ErrorActionPreference = "Stop"
$failures = [System.Collections.Generic.List[string]]::new()

function Fail([string]$msg) {
    $script:failures.Add($msg) | Out-Null
    Write-Host "FAIL: $msg" -ForegroundColor Red
}

function Pass([string]$msg) {
    Write-Host "PASS: $msg" -ForegroundColor Green
}

Write-Host "=== Makato AVN dogfood · tenant=$TenantId ===" -ForegroundColor Cyan
Write-Host "API=$ApiBase product=makato component=avn"

$tok = ($Token | ForEach-Object { $_.Trim() })
if (-not $tok) {
    # Local ENG path: markland-deploy assume green → SM
    foreach ($n in @("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN", "AWS_PROFILE", "AWS_DEFAULT_PROFILE")) {
        Remove-Item "Env:$n" -ErrorAction SilentlyContinue
    }
    $env:AWS_DEFAULT_REGION = $Region

    $assume = aws sts assume-role `
        --role-arn "arn:aws:iam::${GreenAccount}:role/OrganizationAccountAccessRole" `
        --role-session-name "avn-dogfood" `
        --profile $Profile `
        --output json | ConvertFrom-Json
    $env:AWS_ACCESS_KEY_ID = $assume.Credentials.AccessKeyId
    $env:AWS_SECRET_ACCESS_KEY = $assume.Credentials.SecretAccessKey
    $env:AWS_SESSION_TOKEN = $assume.Credentials.SessionToken

    $tok = aws secretsmanager get-secret-value `
        --secret-id $SecretId `
        --region $Region `
        --query SecretString `
        --output text
    if (-not $tok -or $tok.Length -lt 8) { Fail "empty operator token from $SecretId" }
    else { Pass "token from SM length=$($tok.Length)" }
} else {
    Pass "token from env/param length=$($tok.Length) (CI path)"
}

if ($failures.Count -gt 0) {
    Write-Host "=== DOGFOOD FAIL (auth) ===" -ForegroundColor Red
    exit 1
}

$headers = @{ "X-Markland-Operator-Token" = $tok.Trim() }

# 1) Static desk shell
try {
    $html = Invoke-WebRequest -Uri "$OpsBase/avn.html" -UseBasicParsing -TimeoutSec 30
    if ($html.StatusCode -ne 200) { Fail "avn.html status $($html.StatusCode)" }
    elseif ($html.Content -notmatch "avn-desk|AVN Desk") { Fail "avn.html missing desk chrome" }
    else { Pass "avn.html shell 200" }
} catch {
    Fail "avn.html fetch: $($_.Exception.Message)"
}

# 2) FilmHealth
try {
    $st = Invoke-RestMethod -Uri "$ApiBase/ops/catalog/avn/status" -Headers $headers -TimeoutSec 60
    if ($st.component -ne "avn") { Fail "status.component=$($st.component)" } else { Pass "component=avn" }
    if ($st.tenant_id -and $st.tenant_id -ne $TenantId) {
        Fail "tenant_id=$($st.tenant_id) expected $TenantId"
    } else { Pass "tenant_id=$($st.tenant_id)" }

    $swarm = [string]$st.swarm
    if ($swarm -notmatch "(?i)audio" -or $swarm -notmatch "(?i)visual" -or $swarm -notmatch "(?i)narrative") {
        Fail "swarm doctrine missing full AVN (audio/visual/narrative): $swarm"
    } else { Pass "swarm doctrine is full AVN" }

    $bind = if ($null -ne $st.bind_rate_pct) { [double]$st.bind_rate_pct }
    elseif ($null -ne $st.bind_rate) { [double]$st.bind_rate * 100 }
    else { $null }
    if ($null -eq $bind -or $bind -lt $MinBindPct) {
        Fail "bind_rate_pct=$bind min=$MinBindPct"
    } else { Pass "bind_rate_pct=$bind" }

    $enroll = $st.speakers_enrolled
    if ($null -eq $enroll -or [int]$enroll -lt $MinEnroll) {
        Fail "speakers_enrolled=$enroll min=$MinEnroll"
    } else { Pass "speakers_enrolled=$enroll" }

    if ($st.voice_job_status -notin @("COMPLETED", "COMPLETED_WITH_ERRORS")) {
        Fail "voice_job_status=$($st.voice_job_status)"
    } else { Pass "voice_job_status=$($st.voice_job_status)" }

    $ex = $st.example_scene
    if (-not $ex) { Fail "missing example_scene" }
    else {
        $face = @($ex.face)
        $voice = @($ex.voice)
        if ($face -notcontains $ExpectFace) { Fail "example face missing $ExpectFace got $($face -join ',')" }
        else { Pass "example face has $ExpectFace" }
        if ($voice -notcontains $ExpectVoice) { Fail "example voice missing $ExpectVoice got $($voice -join ',')" }
        else { Pass "example voice has $ExpectVoice" }
    }

    if ($st.missions) {
        $mods = @($st.missions | ForEach-Object { $_.modality }) -join ","
        Pass "missions modalities: $mods"
    } else {
        Write-Host "WARN: missions[] not in status yet (API deploy pending)" -ForegroundColor Yellow
    }
} catch {
    Fail "status: $($_.Exception.Message)"
    if ($_.ErrorDetails.Message) { Write-Host $_.ErrorDetails.Message }
}

# 3) Presence probe scene
try {
    $p = Invoke-RestMethod -Uri "$ApiBase/ops/catalog/avn/presence/$ProbeScene" -Headers $headers -TimeoutSec 60
    $pr = $p.presence
    if (-not $pr) { Fail "no presence payload for $ProbeScene" }
    else {
        $face = @($pr.face)
        $voice = @($pr.voice)
        if ($face -notcontains $ExpectFace) { Fail "$ProbeScene face missing $ExpectFace" }
        else { Pass "$ProbeScene face=$ExpectFace" }
        if ($voice -notcontains $ExpectVoice) { Fail "$ProbeScene voice missing $ExpectVoice" }
        else { Pass "$ProbeScene voice=$ExpectVoice" }
        if (-not $pr.has_face -or -not $pr.has_voice) {
            Fail "$ProbeScene has_face=$($pr.has_face) has_voice=$($pr.has_voice)"
        } else { Pass "$ProbeScene has face+voice flags" }
    }
} catch {
    Fail "presence: $($_.Exception.Message)"
}

# 4) Scene inventory (catalog — public)
try {
    $sc = Invoke-RestMethod -Uri "$ApiBase/ops/catalog/assets?type=scene&limit=5&offset=0" -TimeoutSec 60
    $total = $sc.total
    if (-not $total -or [int]$total -lt 10) { Fail "scene total=$total" }
    else { Pass "scene inventory total=$total" }
} catch {
    Fail "scenes: $($_.Exception.Message)"
}

# 5) Operator full Reel (Makato product surface)
try {
    $reel = Invoke-RestMethod -Uri "https://operator.marklandmakato.one/v1/avn/$TenantId/reel" -TimeoutSec 120
    $rt = $reel.total
    $rc = @($reel.scenes).Count
    if (-not $rt -or [int]$rt -lt 10) { Fail "operator reel total=$rt" }
    elseif ($rc -lt 10) { Fail "operator reel scenes array=$rc" }
    else { Pass "operator reel total=$rt scenes=$rc product=$($reel.product)" }
} catch {
    Fail "operator reel: $($_.Exception.Message)"
}

Write-Host ""
if ($failures.Count -gt 0) {
    Write-Host "=== DOGFOOD FAIL ($($failures.Count)) tenant=$TenantId ===" -ForegroundColor Red
    $failures | ForEach-Object { Write-Host " - $_" }
    exit 1
}

Write-Host "=== DOGFOOD PASS tenant=$TenantId · Makato AVN ===" -ForegroundColor Green
exit 0
