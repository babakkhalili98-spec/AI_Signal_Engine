
param(
    [string]$File = "",
    [switch]$NoTests,
    [switch]$FixSafe,
    [switch]$VerboseOutput
)

$ErrorActionPreference = "Continue"

# ============================================================
# AI_Signal_Engine Diagnostic Tool
# Version: 1.0
# Purpose:
#   - Detect Python syntax errors
#   - Detect broken triple-quoted strings
#   - Detect indentation errors
#   - Check project structure
#   - Check missing package files
#   - Detect duplicate Python module names
#   - Check main.py import
#   - Run pytest when available
#   - Create a diagnostic report
#
# Usage:
#   .\tools\diagnose.ps1
#   .\tools\diagnose.ps1 -File "RnD\backtest_engine.py"
#   .\tools\diagnose.ps1 -NoTests
#   .\tools\diagnose.ps1 -FixSafe
# ============================================================

$ProjectRoot = (Get-Location).Path
$ToolsDir = Join-Path $ProjectRoot "tools"
$ReportsDir = Join-Path $ProjectRoot "reports"
$ReportFile = Join-Path $ReportsDir "diagnostic_latest.txt"

New-Item -ItemType Directory -Force -Path $ToolsDir | Out-Null
New-Item -ItemType Directory -Force -Path $ReportsDir | Out-Null

$Report = New-Object System.Collections.Generic.List[string]

$Stats = [ordered]@{
    FilesChecked      = 0
    SyntaxPassed      = 0
    SyntaxFailed      = 0
    StructureProblems = 0
    ImportPassed      = 0
    ImportFailed      = 0
    TestsPassed       = 0
    TestsFailed       = 0
}

function Add-Report {
    param(
        [string]$Text = "",
        [ConsoleColor]$Color = [ConsoleColor]::Gray
    )

    Write-Host $Text -ForegroundColor $Color
    $Report.Add($Text)
}

function Add-Section {
    param([string]$Title)

    Add-Report ""
    Add-Report ("=" * 72) Cyan
    Add-Report $Title Cyan
    Add-Report ("=" * 72) Cyan
}

function Get-RelativePath {
    param([string]$FullPath)

    if ($FullPath.StartsWith($ProjectRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
        return $FullPath.Substring($ProjectRoot.Length).TrimStart('\', '/')
    }

    return $FullPath
}

function Test-CommandExists {
    param([string]$CommandName)

    return $null -ne (Get-Command $CommandName -ErrorAction SilentlyContinue)
}

function Get-PythonVersion {
    Add-Section "PYTHON ENVIRONMENT"

    if (-not (Test-CommandExists "python")) {
        Add-Report "FAIL - Python was not found in PATH." Red
        return
    }

    $versionOutput = & python --version 2>&1
    $exitCode = $LASTEXITCODE

    if ($exitCode -eq 0) {
        Add-Report "Python: $versionOutput" Green
    }
    else {
        Add-Report "FAIL - Unable to execute Python." Red
    }

    try {
        $detail = & python -c "import sys; print(sys.executable); print(sys.version)" 2>&1

        if ($detail) {
            foreach ($line in $detail) {
                Add-Report "  $line" Gray
            }
        }
    }
    catch {
        Add-Report "WARNING - Could not retrieve Python executable information." Yellow
    }
}

function Test-RequiredStructure {
    Add-Section "PROJECT STRUCTURE"

    $requiredItems = @(
        "main.py",
        "settings.py",
        "core",
        "RnD"
    )

    foreach ($item in $requiredItems) {
        $path = Join-Path $ProjectRoot $item

        if (Test-Path -LiteralPath $path) {
            Add-Report "PASS  $item" Green
        }
        else {
            Add-Report "MISS  $item" Red
            $Stats.StructureProblems++
        }
    }

    Add-Report ""
    Add-Report "Python package directories:" Yellow

    $directories = Get-ChildItem `
        -LiteralPath $ProjectRoot `
        -Directory `
        -Recurse `
        -ErrorAction SilentlyContinue |
        Where-Object {
            $_.FullName -notmatch '\\(\.git|__pycache__|\.venv|venv|env|node_modules)\\'
        }

    foreach ($directory in $directories) {
        $initFile = Join-Path $directory.FullName "__init__.py"

        if (Test-Path -LiteralPath $initFile) {
            $relative = Get-RelativePath $directory.FullName
            Add-Report "  PACKAGE $relative" Gray
        }
    }
}

function Get-PythonFiles {
    $allPythonFiles = Get-ChildItem `
        -LiteralPath $ProjectRoot `
        -Filter "*.py" `
        -File `
        -Recurse `
        -ErrorAction SilentlyContinue

    return $allPythonFiles | Where-Object {
        $_.FullName -notmatch '\\(\.git|__pycache__|\.venv|venv|env|node_modules)\\'
    }
}

function Test-TripleQuotes {
    param([string]$Target)

    Add-Report "Triple-quote analysis:" Yellow

    if (-not (Test-Path -LiteralPath $Target)) {
        Add-Report "  Could not read target file." Red
        return
    }

    $lines = Get-Content -LiteralPath $Target -ErrorAction SilentlyContinue

    if ($null -eq $lines) {
        Add-Report "  Could not read target file." Red
        return
    }

    $markerCount = 0
    $markerLines = New-Object System.Collections.Generic.List[object]

    for ($i = 0; $i -lt $lines.Count; $i++) {
        $count = ([regex]::Matches($lines[$i], '"""')).Count

        if ($count -gt 0) {
            $markerCount += $count

            $markerLines.Add([PSCustomObject]@{
                Line  = $i + 1
                Count = $count
                Text  = $lines[$i].Trim()
            })
        }
    }

    if ($markerCount -eq 0) {
        Add-Report "  No triple-quote markers found." Gray
        return
    }

    foreach ($entry in $markerLines) {
        Add-Report (
            "  Line {0,-5} markers={1}  {2}" -f `
            $entry.Line,
            $entry.Count,
            $entry.Text
        ) Gray
    }

    Add-Report "  Total markers: $markerCount" Gray

    if (($markerCount % 2) -ne 0) {
        Add-Report "  FAIL - Odd number of triple-quote markers." Red
        Add-Report "  LIKELY CAUSE - An unclosed triple-quoted string exists." Magenta
    }
    else {
        Add-Report "  PASS - Triple-quote marker count is even." Green
    }
}

function Test-PythonSyntax {
    param([string]$Target)

    if (-not (Test-CommandExists "python")) {
        Add-Report "SKIP - Python unavailable." Yellow
        return $false
    }

    $relative = Get-RelativePath $Target

    Add-Report ""
    Add-Report "FILE: $relative" White

    $Stats.FilesChecked++

    $compileOutput = & python -m py_compile $Target 2>&1
    $exitCode = $LASTEXITCODE

    if ($compileOutput) {
        foreach ($line in $compileOutput) {
            Add-Report "  $line" $(if ($exitCode -eq 0) { "Gray" } else { "Red" })
        }
    }

    if ($exitCode -eq 0) {
        Add-Report "  PASS - Syntax valid." Green
        $Stats.SyntaxPassed++
        return $true
    }

    $Stats.SyntaxFailed++
    Add-Report "  FAIL - Syntax error." Red

    $errorText = ($compileOutput -join "`n")

    if ($errorText -match "unterminated triple-quoted string") {
        Add-Report "  CATEGORY: Unterminated triple-quoted string." Magenta
        Test-TripleQuotes -Target $Target
    }
    elseif ($errorText -match "unterminated string literal") {
        Add-Report "  CATEGORY: Unterminated string literal." Magenta
    }
    elseif ($errorText -match "IndentationError") {
        Add-Report "  CATEGORY: Indentation error." Magenta
    }
    elseif ($errorText -match "TabError") {
        Add-Report "  CATEGORY: Tab/space indentation conflict." Magenta
    }
    elseif ($errorText -match "invalid syntax") {
        Add-Report "  CATEGORY: Invalid Python syntax." Magenta
    }
    else {
        Add-Report "  CATEGORY: Python parser error." Magenta
    }

    return $false
}

function Test-TargetFile {
    param([string]$RelativeFile)

    $target = Join-Path $ProjectRoot $RelativeFile

    if (-not (Test-Path -LiteralPath $target)) {
        Add-Report "FAIL - File not found: $RelativeFile" Red
        return
    }

    Add-Section "TARGET FILE DIAGNOSTIC"

    Test-PythonSyntax -Target $target | Out-Null

    Add-Report ""
    Test-TripleQuotes -Target $target

    if ($VerboseOutput) {
        Add-Report ""
        Add-Report "First 60 lines:" Yellow

        $content = Get-Content -LiteralPath $target -ErrorAction SilentlyContinue

        if ($content) {
            $limit = [Math]::Min(60, $content.Count)

            for ($i = 0; $i -lt $limit; $i++) {
                Add-Report (
                    "{0,4}: {1}" -f ($i + 1), $content[$i]
                ) Gray
            }
        }
    }
}

function Test-AllPythonFiles {
    Add-Section "PYTHON SYNTAX SCAN"

    $files = Get-PythonFiles

    if (-not $files -or $files.Count -eq 0) {
        Add-Report "No Python files found." Red
        return
    }

    foreach ($file in $files) {
        Test-PythonSyntax -Target $file.FullName | Out-Null
    }

    Add-Report ""
    Add-Report "Files checked : $($Stats.FilesChecked)" Gray
    Add-Report "Syntax PASS   : $($Stats.SyntaxPassed)" Green
    Add-Report "Syntax FAIL   : $($Stats.SyntaxFailed)" $(if ($Stats.SyntaxFailed -eq 0) { "Green" } else { "Red" })
}

function Test-DuplicateModules {
    Add-Section "DUPLICATE PYTHON MODULE NAMES"

    $files = Get-PythonFiles

    $groups = $files |
        Group-Object -Property Name |
        Where-Object { $_.Count -gt 1 }

    if (-not $groups -or $groups.Count -eq 0) {
        Add-Report "PASS - No duplicate Python filenames detected." Green
        return
    }

    foreach ($group in $groups) {
        Add-Report "DUPLICATE: $($group.Name)" Yellow

        foreach ($file in $group.Group) {
            Add-Report "  $(Get-RelativePath $file.FullName)" Gray
        }
    }
}

function Test-MainImport {
    Add-Section "MAIN IMPORT TEST"

    $mainPath = Join-Path $ProjectRoot "main.py"

    if (-not (Test-Path -LiteralPath $mainPath)) {
        Add-Report "SKIP - main.py does not exist." Yellow
        return
    }

    if (-not (Test-CommandExists "python")) {
        Add-Report "SKIP - Python unavailable." Yellow
        return
    }

    Add-Report "Running: python -c ""import main""" Yellow

    $output = & python -c "import main" 2>&1
    $exitCode = $LASTEXITCODE

    if ($output) {
        foreach ($line in $output) {
            Add-Report "  $line" $(if ($exitCode -eq 0) { "Gray" } else { "Red" })
        }
    }

    if ($exitCode -eq 0) {
        Add-Report "PASS - main.py imported successfully." Green
        $Stats.ImportPassed++
    }
    else {
        Add-Report "FAIL - main.py import failed." Red
        $Stats.ImportFailed++

        $errorText = ($output -join "`n")

        if ($errorText -match "ModuleNotFoundError") {
            Add-Report "CATEGORY: Missing module / wrong project structure / wrong import path." Magenta
        }
        elseif ($errorText -match "ImportError") {
            Add-Report "CATEGORY: ImportError." Magenta
        }
        elseif ($errorText -match "SyntaxError") {
            Add-Report "CATEGORY: A dependency contains invalid Python syntax." Magenta
        }
    }
}

function Test-Pytest {
    if ($NoTests) {
        Add-Section "TESTS"
        Add-Report "Tests skipped because -NoTests was supplied." Yellow
        return
    }

    Add-Section "TESTS"

    if (-not (Test-CommandExists "pytest")) {
        Add-Report "pytest not found in PATH." Yellow
        Add-Report "Tests skipped." Gray
        return
    }

    Add-Report "Running pytest..." Yellow

    $output = & pytest -q 2>&1
    $exitCode = $LASTEXITCODE

    if ($output) {
        foreach ($line in $output) {
            Add-Report "  $line" $(if ($exitCode -eq 0) { "Gray" } else { "Red" })
        }
    }

    if ($exitCode -eq 0) {
        Add-Report "PASS - Tests completed successfully." Green
        $Stats.TestsPassed++
    }
    else {
        Add-Report "FAIL - Tests returned exit code $exitCode." Red
        $Stats.TestsFailed++
    }
}

function Test-SafeFixes {
    if (-not $FixSafe) {
        return
    }

    Add-Section "SAFE AUTOMATIC FIXES"

    Add-Report "Safe fix mode enabled." Yellow
    Add-Report "Only obvious Markdown pollution in Python future-import lines will be considered." Gray

    $files = Get-PythonFiles

    foreach ($file in $files) {
        $lines = Get-Content -LiteralPath $file.FullName -ErrorAction SilentlyContinue

        if (-not $lines) {
            continue
        }

        $changed = $false

        for ($i = 0; $i -lt $lines.Count; $i++) {
            if ($lines[$i] -match '^\s*from\s+\*\*future\*\*\s+import\s+annotations\s*$') {
                $indent = ($lines[$i] -replace '^(\s*).*$', '$1')
                $lines[$i] = "${indent}from __future__ import annotations"
                $changed = $true

                Add-Report (
                    "FIXED: $(Get-RelativePath $file.FullName) line $($i + 1)"
                ) Green
            }
        }

        if ($changed) {
            Set-Content `
                -LiteralPath $file.FullName `
                -Value $lines `
                -Encoding UTF8

            Add-Report "  File updated." Green
        }
    }
}

function Write-FinalSummary {
    Add-Section "FINAL DIAGNOSTIC SUMMARY"

    Add-Report "Project root       : $ProjectRoot" Gray
    Add-Report "Report             : $ReportFile" Gray
    Add-Report ""

    Add-Report "Python files checked: $($Stats.FilesChecked)" Gray
    Add-Report "Syntax passed       : $($Stats.SyntaxPassed)" Green
    Add-Report "Syntax failed       : $($Stats.SyntaxFailed)" $(if ($Stats.SyntaxFailed -eq 0) { "Green" } else { "Red" })
    Add-Report "Structure problems  : $($Stats.StructureProblems)" $(if ($Stats.StructureProblems -eq 0) { "Green" } else { "Red" })
    Add-Report "Main import passed  : $($Stats.ImportPassed)" Green
    Add-Report "Main import failed  : $($Stats.ImportFailed)" $(if ($Stats.ImportFailed -eq 0) { "Green" } else { "Red" })
    Add-Report "Tests passed        : $($Stats.TestsPassed)" Green
    Add-Report "Tests failed        : $($Stats.TestsFailed)" $(if ($Stats.TestsFailed -eq 0) { "Green" } else { "Red" })

    Add-Report ""

    $problemCount =
        $Stats.SyntaxFailed +
        $Stats.StructureProblems +
        $Stats.ImportFailed +
        $Stats.TestsFailed

    if ($problemCount -eq 0) {
        Add-Report "OVERALL STATUS: PASS" Green
    }
    else {
        Add-Report "OVERALL STATUS: PROBLEMS DETECTED" Red
        Add-Report ""
        Add-Report "The report above contains the exact failing files and categories." Yellow
    }

    try {
        $Report | Set-Content -LiteralPath $ReportFile -Encoding UTF8
        Add-Report ""
        Add-Report "Diagnostic report saved successfully." Green
    }
    catch {
        Add-Report ""
        Add-Report "WARNING - Could not save diagnostic report." Yellow
    }
}

# ============================================================
# MAIN
# ============================================================

Add-Section "AI SIGNAL ENGINE DIAGNOSTIC"

Add-Report "Diagnostic tool version: 1.0" Gray
Add-Report "Started: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" Gray
Add-Report "Project root: $ProjectRoot" Gray

Get-PythonVersion
Test-RequiredStructure
Test-SafeFixes

if ($File -ne "") {
    Test-TargetFile -RelativeFile $File
}
else {
    Test-AllPythonFiles
}

Test-DuplicateModules
Test-MainImport
Test-Pytest

Write-FinalSummary

