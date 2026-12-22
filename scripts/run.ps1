# Script di avvio rapido per PoliTo Study Engine (Drive-first)
try {
    $OutputEncoding = [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()
} catch {
    # Non-interactive host without console handle
}
$env:PYTHONIOENCODING = "utf-8"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
Set-Location $ProjectRoot

[string[]]$cliArgs = if ($args.Count -eq 0) { @('status') } else { @($args) }

if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3.11 src/cli.py @cliArgs
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    & python src/cli.py @cliArgs
} else {
    throw "Python 3.11+ non trovato nel PATH."
}
exit $LASTEXITCODE
