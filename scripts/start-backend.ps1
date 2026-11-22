param(
    [switch]$NoBrowser,
    [ValidateRange(1024, 65535)][int]$Port = 8000
)

# Compatibility entry point retained for existing shortcuts.
$taskArguments = @{ Port = $Port }
if ($NoBrowser) { $taskArguments.NoBrowser = $true }
& (Join-Path $PSScriptRoot 'start.ps1') @taskArguments
exit $LASTEXITCODE
