# TCT-024 remediation verification, Windows PowerShell 5.1.
# Execute from an isolated worktree in a child PowerShell process.
$ErrorActionPreference = 'Stop'
$Baseline = '82e3914b25cfe9ba5ceacffa1d5ae14d2dcb67ae'
$Evaluation = '5b8d3eec236733a68e0b085f24ba641c11ef940d'
$Branch = 'tct/TCT-024-remediation'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
Set-Location $Root
$Evidence = Join-Path $env:TEMP ('TCT-024-remediation-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $Evidence | Out-Null
$Results = New-Object System.Collections.ArrayList
$Saved = @{}
foreach ($Name in @('HOME','USERPROFILE','VSPH_LEADS_DB','VSPH_PROVIDER_METADATA_AUTHORIZED','PLAYWRIGHT_BROWSERS_PATH','OPENAI_API_KEY','VSPH_OPENAI_API_KEY')) {
    $Saved[$Name] = [Environment]::GetEnvironmentVariable($Name, 'Process')
}
function Check {
    param([string]$Name, [string]$Program, [string[]]$Arguments, [switch]$Required, [string]$JUnitPath)
    Write-Host ""
    Write-Host "=== $Name ===" -ForegroundColor Cyan
    Write-Host "$Program $($Arguments -join ' ')"
    $Timer = [Diagnostics.Stopwatch]::StartNew()
    $Code = -1
    try {
        & $Program @Arguments
        $Code = $LASTEXITCODE
    } catch {
        Write-Host $_ -ForegroundColor Red
    } finally {
        $Timer.Stop()
    }
    $Status = if ($Code -eq 0) { 'PASS' } else { 'FAIL' }
    if ($Code -eq 0 -and $JUnitPath) {
        if (-not (Test-Path -LiteralPath $JUnitPath)) {
            $Status = 'BLOCKED'
        } else {
            [xml]$JUnit = Get-Content -LiteralPath $JUnitPath -Raw
            $Cases = @($JUnit.SelectNodes('//testcase'))
            $Passed = @($Cases | Where-Object { -not $_.SelectSingleNode('skipped|failure|error') })
            if ($Cases.Count -eq 0 -or $Passed.Count -eq 0) {
                $Status = 'SKIPPED'
            } elseif (@($Cases | Where-Object { $_.SelectSingleNode('skipped') }).Count -gt 0) {
                $Status = 'PARTIAL'
            }
        }
    }
    [void]$Results.Add([pscustomobject]@{Check=$Name; Status=$Status; ExitCode=$Code; Seconds=[math]::Round($Timer.Elapsed.TotalSeconds,2)})
    if ($Required -and $Status -ne 'PASS') { throw "Required prerequisite failed: $Name" }
}
$Transcript = Join-Path $Evidence 'verification.log'
Start-Transcript -Path $Transcript
try {
    if ((git branch --show-current) -ne $Branch) { throw 'Wrong remediation branch' }
    Check 'Pinned baseline ancestry' git @('merge-base','--is-ancestor',$Baseline,'HEAD') -Required
    Check 'Evaluation evidence ancestry' git @('merge-base','--is-ancestor',$Evaluation,'HEAD') -Required
    $Changed = @(git diff --name-only $Evaluation)
    if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect scope' }
    if (@($Changed | Where-Object { $_ -notmatch '^(src/vsph_leads/(qualification|knowledge_versioning|campaign_journey|review_export|operations|durable_run)/|src/vsph_leads/(app|cli|db)\.py$|frontend/src/(campaign-journey|qualification|features/operations)/|tests/features/(evaluation|qualification|knowledge-versioning|operations)/|migrations/versions/0017_operations_tracking\.py$|docs/(13_OPERATIONS\.md|tickets/TCT-024-evaluation\.md)$|pyproject\.toml$|uv\.lock$)' }).Count -gt 0) {
        throw 'Changes outside authorized remediation scope'
    }
    $Dirty = @(git status --porcelain)
    if ($LASTEXITCODE -ne 0 -or $Dirty.Count -gt 0) { throw 'Worktree is not clean; inspect before testing' }
    git rev-parse HEAD
    git status --short
    git diff --stat $Baseline
    Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,TotalVisibleMemorySize,FreePhysicalMemory | Format-List
    Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors | Format-List
    git --version
    uv --version
    node --version
    npm.cmd --version
    if (-not $env:PLAYWRIGHT_BROWSERS_PATH) {
        $env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $env:LOCALAPPDATA 'ms-playwright'
    }
    Check 'Locked Python dependencies' uv @('sync','--locked','--extra','test') -Required
    Check 'Locked frontend dependencies' npm.cmd @('--prefix','frontend','ci') -Required
    Check 'Chromium install' uv @('run','--locked','--extra','test','playwright','install','chromium')
    Check 'Python version' uv @('run','--locked','--extra','test','python','--version')
    Check 'Playwright version' uv @('run','--locked','--extra','test','playwright','--version')
    Check 'Chromium version' uv @('run','--locked','--extra','test','python','-c','from playwright.sync_api import sync_playwright; p=sync_playwright().start(); b=p.chromium.launch(); print(b.version); b.close(); p.stop()')
    $SyntheticHome = Join-Path $Evidence 'synthetic-home'
    New-Item -ItemType Directory -Path $SyntheticHome | Out-Null
    $env:HOME = $SyntheticHome
    $env:USERPROFILE = $SyntheticHome
    $env:VSPH_LEADS_DB = Join-Path $Evidence 'isolated.sqlite3'
    $env:VSPH_PROVIDER_METADATA_AUTHORIZED = '0'
    Remove-Item Env:OPENAI_API_KEY -ErrorAction SilentlyContinue
    Remove-Item Env:VSPH_OPENAI_API_KEY -ErrorAction SilentlyContinue
    Check 'TypeScript typecheck' npm.cmd @('--prefix','frontend','run','typecheck') -Required
    Check 'Frontend build' npm.cmd @('--prefix','frontend','run','build') -Required
    if (-not (Test-Path (Join-Path $Root 'frontend/dist/index.html') -PathType Leaf)) { throw 'Frontend build did not produce index.html' }
    Check 'Application and evaluation syntax' uv @('run','--locked','--extra','test','python','-m','compileall','-q','src','migrations','tests/features/evaluation')
    Check 'Evaluation arithmetic tests' uv @('run','--locked','--extra','test','pytest','-v','-rs','tests/features/evaluation/test_tct024_metrics.py')
    Check 'Focused remediation regression' uv @('run','--locked','--extra','test','pytest','-q','-rs','tests/features/qualification','tests/features/knowledge-versioning','tests/features/operations','tests/features/campaign-journey','tests/features/review-export',"--junitxml=$Evidence\focused.xml") -JUnitPath "$Evidence\focused.xml"
    # Focused and full suite overlap; do not add the test counts.
    Check 'Complete regression' uv @('run','--locked','--extra','test','pytest','-q','-rs','--durations=20',"--junitxml=$Evidence\full-regression.xml") -JUnitPath "$Evidence\full-regression.xml"
    Check 'B0/A1 replay and defect probes' uv @('run','--locked','--extra','test','python','tests/features/evaluation/run_tct024_replay.py','--output',"$Evidence\evaluation.json")
    Check 'Chromium operator workflow' uv @('run','--locked','--extra','test','pytest','-v','-rs','-s','tests/features/campaign-journey/test_campaign_ui.py',"--junitxml=$Evidence\campaign-ui.xml") -JUnitPath "$Evidence\campaign-ui.xml"
    Check 'M0 discovery' uv @('run','--locked','--extra','test','pytest','-v','-rs','spikes/m0/discovery/tests')
    foreach ($Probe in @('runtime','website','contacts')) {
        $Path = Join-Path $Root "spikes/m0/$Probe"
        if (-not (Test-Path $Path)) {
            [void]$Results.Add([pscustomobject]@{Check="M0 $Probe";Status='NOT RUN';ExitCode=$null;Seconds=0})
            continue
        }
        Push-Location $Path
        try { Check "M0 $Probe" uv @('run','python','-m','unittest','discover','-s','tests','-v') }
        finally { Pop-Location }
    }
    Check 'Committed diff check' git @('diff','--check',"$Baseline...HEAD")
    Check 'Working-tree diff check' git @('diff','--check')
    Check 'Staged diff check' git @('diff','--cached','--check')
    # Editable Python install generates this directory in the source tree.
    # The initial clean-worktree check guarantees it did not exist as an
    # untracked directory before verification. Do not remove other files.
    $Egg = Join-Path $Root 'src/vsph_leads.egg-info'
    $Generated = @(git status --porcelain -- 'src/vsph_leads.egg-info/')
    if ($Generated.Count -eq 1 -and $Generated[0] -eq '?? src/vsph_leads.egg-info/') {
        Move-Item -LiteralPath $Egg -Destination (Join-Path $Evidence 'generated-egg-info')
    }
    git status --short
    if (@(git status --porcelain).Count -gt 0) {
        throw 'Worktree changed during verification; inspect generated or modified files'
    }
    git rev-parse HEAD
} catch {
    Write-Host "VERIFICATION BLOCKED: $_" -ForegroundColor Red
    [void]$Results.Add([pscustomobject]@{Check='Verification execution';Status='BLOCKED';ExitCode=$null;Seconds=0})
} finally {
    foreach ($Name in $Saved.Keys) {
        [Environment]::SetEnvironmentVariable($Name,$Saved[$Name],'Process')
    }
    $Results | Format-Table -AutoSize
    $Results | Export-Csv (Join-Path $Evidence 'verification-summary.csv') -NoTypeInformation
    ConvertTo-Json -InputObject @($Results.ToArray()) -Depth 10 | Set-Content (Join-Path $Evidence 'verification-summary.json') -Encoding UTF8
    Stop-Transcript
    $Files = @(Get-ChildItem $Evidence -File | Where-Object { $_.Name -in @('verification.log','verification-summary.csv','verification-summary.json','evaluation.json','full-regression.xml','focused.xml','campaign-ui.xml') } | Select-Object -ExpandProperty FullName)
    $Zip = "$Evidence.zip"
    Compress-Archive -Path $Files -DestinationPath $Zip
    Write-Host "Evidence ZIP (upload for review): $Zip" -ForegroundColor Cyan
    Write-Host 'Command success is not acceptance; inspect pytest skips and evaluation JSON. No release or PR created.'
}
if (@($Results | Where-Object { $_.Status -ne 'PASS' }).Count -gt 0) { exit 1 }
