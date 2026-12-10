$ErrorActionPreference = 'Stop'

function Invoke-Checked {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Program failed with exit code $LASTEXITCODE"
    }
}

Push-Location (Resolve-Path (Join-Path $PSScriptRoot '../../..'))
try {
    Invoke-Checked git @('rev-parse', 'HEAD')
    Invoke-Checked git @('status', '--short')
    Invoke-Checked git @('fetch', 'upstream', 'main')
    Invoke-Checked git @('merge-base', '--is-ancestor', 'upstream/main', 'HEAD')
    Invoke-Checked uv @('sync', '--locked', '--extra', 'test')
    Invoke-Checked npm @('--prefix', 'frontend', 'ci')
    Invoke-Checked npm @('--prefix', 'frontend', 'run', 'build')
    Invoke-Checked uv @('run', '--locked', '--extra', 'test', 'pytest', '-q', '-rs')
    Invoke-Checked git @('diff', '--check', 'upstream/main...HEAD')
    Invoke-Checked git @('diff', '--check')
    Invoke-Checked git @('diff', '--cached', '--check')
    Write-Host 'Consolidated automated verification completed. Review all reported skips before acceptance.'
}
finally {
    Pop-Location
}
