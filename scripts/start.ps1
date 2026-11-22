param(
    [ValidateSet('start', 'setup', 'stop', 'status', 'backup')][string]$Command = 'start',
    [ValidateRange(1024, 65535)][int]$Port = 8000,
    [switch]$NoBrowser,
    [switch]$Force
)
$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent $PSScriptRoot
$taskScript = Join-Path $PSScriptRoot 'manage.py'
$taskPython = Join-Path $taskRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $taskPython)) {
    $taskPython = $null
    foreach ($taskCandidate in @('python', 'python3', 'py')) {
        $taskExecutable = Get-Command $taskCandidate -ErrorAction SilentlyContinue
        if ($taskExecutable) {
            try {
                & $taskExecutable.Source -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)' 2>$null
                if ($LASTEXITCODE -eq 0) { $taskPython = $taskExecutable.Source; break }
            } catch { }
        }
    }
}
if (-not $taskPython) {
    Write-Host 'Please install Python 3.12+ from https://www.python.org/downloads/ and enable Add python.exe to PATH.'
    exit 1
}
$taskArguments = @($taskScript, $Command, '--port', "$Port")
if ($NoBrowser) { $taskArguments += '--no-browser' }
if ($Force) { $taskArguments += '--force' }
& $taskPython @taskArguments
exit $LASTEXITCODE
