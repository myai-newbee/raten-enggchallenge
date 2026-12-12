<#
.SYNOPSIS
  Single test-harness entry point for CI and agents.

.DESCRIPTION
  Runs one test suite: unit (tests/unit) or qa (tests/qa).
  Framework v1 has no application, so a suite with no test files passes,
  unless REQUIRE_TESTS=1 is set (the first application ticket turns this on).
  Once a suite has test files, the test runner command must be configured
  in the Invoke-Suite function below. Until then the script fails, so
  untested code cannot pass.

.PARAMETER Suite
  Which suite to run: unit or qa.
#>
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('unit', 'qa')]
    [string]$Suite
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$testDir = Join-Path $root (Join-Path 'tests' $Suite)

function Invoke-Suite {
    # Runs the Python unittest suite for $Suite from the repo root and returns its exit code.
    # python3 is preferred; plain python is the fallback for Windows installs.
    $python = Get-Command python3 -ErrorAction SilentlyContinue
    if (-not $python) {
        $python = Get-Command python -ErrorAction SilentlyContinue
    }
    if (-not $python) {
        throw "Neither python3 nor python was found on PATH."
    }

    Push-Location $root
    try {
        & $python.Source -m unittest discover -s "tests/$Suite" -v | Out-Host
        $exitCode = $LASTEXITCODE
    }
    finally {
        Pop-Location
    }
    return $exitCode
}

$testFiles = @()
if (Test-Path $testDir) {
    $testFiles = @(Get-ChildItem -Path $testDir -Recurse -File -Exclude '.gitkeep')
}

if ($testFiles.Count -eq 0) {
    if ($env:REQUIRE_TESTS -eq '1') {
        Write-Error "Suite '$Suite' has no tests and REQUIRE_TESTS=1."
        exit 1
    }
    Write-Host "verify: suite '$Suite' has no tests yet. Passing (framework v1)."
    exit 0
}

Invoke-Suite
exit $LASTEXITCODE
