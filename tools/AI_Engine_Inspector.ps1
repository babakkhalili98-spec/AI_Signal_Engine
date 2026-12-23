param([string]$ProjectRoot = "", [string]$File = "", [switch]$NoTests)

$diagnosticScript = Join-Path $PSScriptRoot "diagnose.ps1"
if (-not (Test-Path -LiteralPath $diagnosticScript -PathType Leaf)) {
    Write-Error "Diagnostic implementation was not found: $diagnosticScript"
    exit 2
}

$commandArgs = @(
    "-NoLogo",
    "-NoProfile",
    "-ExecutionPolicy",
    "Bypass",
    "-File",
    $diagnosticScript
)

if (-not [string]::IsNullOrWhiteSpace($ProjectRoot)) {
    $commandArgs += @("-ProjectRoot", $ProjectRoot)
}
if (-not [string]::IsNullOrWhiteSpace($File)) {
    $commandArgs += @("-File", $File)
}
if ($NoTests) {
    $commandArgs += "-NoTests"
}

& powershell.exe @commandArgs
exit $LASTEXITCODE
