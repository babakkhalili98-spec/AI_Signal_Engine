param([string]$ProjectRoot = "", [string]$File = "", [switch]$NoTests)
$ErrorActionPreference = "Stop"
if ([string]::IsNullOrWhiteSpace($ProjectRoot)) { $ProjectRoot = Split-Path -Parent $PSScriptRoot }
$ProjectRoot = (Resolve-Path -LiteralPath $ProjectRoot).Path
$ReportDir = Join-Path $ProjectRoot "reports"
New-Item -ItemType Directory -Force -Path $ReportDir | Out-Null
$Findings = New-Object System.Collections.Generic.List[object]
function Add-Finding {
 param([string]$Level,[string]$Code,[string]$Message,[string]$Path="")
 $Findings.Add([PSCustomObject]@{severity=$Level;code=$Code;path=$Path;message=$Message})
 $color = if ($Level -eq "FAIL") {"Red"} elseif ($Level -eq "WARN") {"Yellow"} elseif ($Level -eq "PASS") {"Green"} else {"Gray"}
 Write-Host "[$Level] $Code $Path - $Message" -ForegroundColor $color
}
$Python = $null
$Prefix = @()
# Prefer the executable on PATH to respect setup-python and active virtual environments.
if (Get-Command python -ErrorAction SilentlyContinue) {
 & python --version *> $null
 if ($LASTEXITCODE -eq 0) {$Python="python"}
}
# Fall back to the Windows launcher if python.exe is unavailable.
if (-not $Python -and (Get-Command py -ErrorAction SilentlyContinue)) {
 & py -3.11 --version *> $null
 if ($LASTEXITCODE -eq 0) {$Python="py";$Prefix=@("-3.11")}
}
if (-not $Python -and (Get-Command py -ErrorAction SilentlyContinue)) {
 & py -3 --version *> $null
 if ($LASTEXITCODE -eq 0) {$Python="py";$Prefix=@("-3")}
}
if ($Python) { Add-Finding "PASS" "PYTHON_FOUND" "Python 3 is available." } else { Add-Finding "FAIL" "PYTHON_MISSING" "Python 3 not found in PATH." }
function Invoke-PythonCommand {
 param([string[]]$Arguments)
 $previousErrorActionPreference = $ErrorActionPreference
 try {
  # Python writes tracebacks to stderr on failures. Keep those lines as
  # captured output instead of allowing PowerShell to abort the diagnostic.
  $ErrorActionPreference = "Continue"
  $commandOutput = @(& $Python @Arguments 2>&1)
  $commandExitCode = $LASTEXITCODE
  return [PSCustomObject]@{
   Output = $commandOutput
   ExitCode = $commandExitCode
  }
 } finally {
  $ErrorActionPreference = $previousErrorActionPreference
 }
}
$required = @("main.py","config/settings.py","core","signal_engine","score","risk","database","RnD","tools/diagnose.ps1","tools/AI_Engine_Inspector.ps1")
foreach ($item in $required) {
 if (Test-Path -LiteralPath (Join-Path $ProjectRoot $item)) { Add-Finding "PASS" "STRUCTURE_OK" "Exists" $item }
 else { Add-Finding "FAIL" "STRUCTURE_MISSING" "Missing required item" $item }
}
$secretFiles = @("github.tokens", ".env", ".token", ".tokens")
foreach ($secretFile in $secretFiles) {
 if (Test-Path -LiteralPath (Join-Path $ProjectRoot $secretFile)) {
  Add-Finding "FAIL" "POSSIBLE_SECRET_FILE" "Credential/configuration file exists; contents were not read. Keep it out of GitHub and rotate exposed credentials." $secretFile
 }
}
$excluded = '[\\/](B83_EXPORT|\.git|__pycache__|\.venv|venv|env|node_modules|\.tox|\.pytest_cache)[\\/]'
$files = @(Get-ChildItem -LiteralPath $ProjectRoot -Filter "*.py" -File -Recurse | Where-Object {$_.FullName -notmatch $excluded})
if ($File) {
 $target = Join-Path $ProjectRoot $File
 if (Test-Path -LiteralPath $target -PathType Leaf) {$files=@(Get-Item -LiteralPath $target)}
 else {Add-Finding "FAIL" "TARGET_FILE_MISSING" "Target file not found" $File;$files=@()}
}
$checked=0;$passed=0;$failed=0
if ($Python) {
 foreach ($source in $files) {
  $checked++
  $pyArgs=@();$pyArgs+=$Prefix;$pyArgs+=@("-m","py_compile",$source.FullName)
  $run = Invoke-PythonCommand -Arguments $pyArgs
  $output = $run.Output
  if ($run.ExitCode -eq 0) {$passed++;Add-Finding "PASS" "SYNTAX_OK" "Syntax valid" $source.FullName}
  else {$failed++;Add-Finding "FAIL" "SYNTAX_ERROR" (($output | ForEach-Object {"$_"}) -join " ") $source.FullName}
 }
}
Add-Finding "INFO" "SYNTAX_TOTAL" "Checked $checked; passed $passed; failed $failed."
$ImportStatus="NOT_RUN"
if ($Python -and $failed -eq 0) {
 $old=Get-Location;$oldEnv=$env:PYTHONDONTWRITEBYTECODE
 try {Set-Location $ProjectRoot;$env:PYTHONDONTWRITEBYTECODE="1";$pyArgs=@();$pyArgs+=$Prefix;$pyArgs+=@("-c","import main");$run=Invoke-PythonCommand -Arguments $pyArgs;$out=$run.Output
  if ($run.ExitCode -eq 0) {$ImportStatus="PASS";Add-Finding "PASS" "MAIN_IMPORT_OK" "import main succeeded."}
  else {$ImportStatus="FAIL";Add-Finding "FAIL" "MAIN_IMPORT_ERROR" (($out | ForEach-Object {"$_"}) -join " ") "main.py"}
 } finally {Set-Location $old;$env:PYTHONDONTWRITEBYTECODE=$oldEnv}
} elseif ($failed -gt 0) {$ImportStatus="SKIPPED_SYNTAX_ERRORS"}
$tests="NOT_RUN"
if ($NoTests) {$tests="SKIPPED_BY_USER"} else {
 $testFiles=@(Get-ChildItem -LiteralPath $ProjectRoot -Recurse -File | Where-Object {$_.FullName -notmatch $excluded -and ($_.Name -like "test_*.py" -or $_.Name -like "*_test.py")})
 if ($testFiles.Count -eq 0) {$tests="NO_TEST_FILES";Add-Finding "WARN" "NO_TESTS" "No pytest test files found."}
 elseif ($Python) {$old=Get-Location;try {Set-Location $ProjectRoot;$pyArgs=@();$pyArgs+=$Prefix;$pyArgs+=@("-m","pytest","-q");$run=Invoke-PythonCommand -Arguments $pyArgs;$out=$run.Output;if ($run.ExitCode -eq 0) {$tests="PASS";Add-Finding "PASS" "PYTEST_PASS" (($out | ForEach-Object {"$_"}) -join " ")} else {$tests="FAIL";Add-Finding "FAIL" "PYTEST_FAIL" (($out | ForEach-Object {"$_"}) -join " ")}} finally {Set-Location $old}}
}
$ruffStatus="NOT_RUN"
if ($Python) {
 $ruffArgs=@();$ruffArgs+=$Prefix;$ruffArgs+=@("-m","ruff","check",$ProjectRoot,"--select","E9,F63,F7,F82","--exclude","B83_EXPORT","--output-format","concise")
 $ruffRun=Invoke-PythonCommand -Arguments $ruffArgs
 if ($ruffRun.ExitCode -eq 0) {
  $ruffStatus="PASS"
  Add-Finding "PASS" "RUFF_PASS" "Ruff critical-error checks passed."
 } else {
  $ruffText=(($ruffRun.Output | ForEach-Object {"$_"}) -join " ")
  if ($ruffText -match "No module named ruff") {
   $ruffStatus="NOT_INSTALLED"
   Add-Finding "WARN" "RUFF_NOT_INSTALLED" "Install requirements-dev.txt to enable Ruff checks."
  } else {
   $ruffStatus="WARNING"
   Add-Finding "WARN" "RUFF_FINDINGS" $ruffText
  }
 }
}

$gitStatus="NOT_AVAILABLE"
$gitCommand=Get-Command git -ErrorAction SilentlyContinue
if ($gitCommand) {
 $previousErrorActionPreference=$ErrorActionPreference
 try {
  $ErrorActionPreference="Continue"
  $gitRoot=@(& git -C $ProjectRoot rev-parse --show-toplevel 2>&1)
  $gitRootExit=$LASTEXITCODE
  if ($gitRootExit -eq 0) {
   $gitBranch=@(& git -C $ProjectRoot branch --show-current 2>&1)
   $gitBranchExit=$LASTEXITCODE
   $gitChanges=@(& git -C $ProjectRoot status --short 2>&1)
   $gitChangesExit=$LASTEXITCODE
   if ($gitBranchExit -eq 0 -and $gitChangesExit -eq 0) {
    $changeCount=@($gitChanges | Where-Object {-not [string]::IsNullOrWhiteSpace("$_")}).Count
    $gitStatus="PASS"
    Add-Finding "PASS" "GIT_STATUS" "Branch $($gitBranch -join ''). Uncommitted changes: $changeCount."
   } else {
    $gitStatus="WARNING"
    Add-Finding "WARN" "GIT_STATUS_ERROR" "Git repository found, but branch/status could not be read."
   }
  } else {
   $gitStatus="NOT_A_REPOSITORY"
   Add-Finding "WARN" "GIT_NOT_REPOSITORY" "Project folder is not inside a Git repository."
  }
 } finally {
  $ErrorActionPreference=$previousErrorActionPreference
 }
} else {
 Add-Finding "WARN" "GIT_NOT_INSTALLED" "Git command was not found."
}

$failures=@($Findings | Where-Object {$_.severity -eq "FAIL"}).Count
$warnings=@($Findings | Where-Object {$_.severity -eq "WARN"}).Count
$status=if ($failures -gt 0) {"FAIL"} elseif ($warnings -gt 0) {"WARNING"} else {"PASS"}
$report=[PSCustomObject]@{project_root=$ProjectRoot;generated_at=(Get-Date).ToString("o");overall_status=$status;files_checked=$checked;syntax_passed=$passed;syntax_failed=$failed;main_import_status=$ImportStatus;tests_status=$tests;ruff_status=$ruffStatus;git_status=$gitStatus;failures=$failures;warnings=$warnings;findings=$Findings.ToArray()}
$report | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $ReportDir "diagnostic_latest.json") -Encoding UTF8
$lines=@("AI SIGNAL ENGINE DIAGNOSTIC","Overall: $status","Files checked: $checked","Syntax passed: $passed","Syntax failed: $failed","Main import: $ImportStatus","Tests: $tests","Ruff: $ruffStatus","Git: $gitStatus","Failures: $failures; Warnings: $warnings","")
foreach ($f in $Findings) {$lines += "[$($f.severity)] $($f.code) $($f.path) - $($f.message)"}
$lines | Set-Content -LiteralPath (Join-Path $ReportDir "diagnostic_latest.txt") -Encoding UTF8
Write-Host "OVERALL STATUS: $status"
Write-Host "Reports saved in reports folder."
if ($failures -gt 0) {exit 1}
exit 0
