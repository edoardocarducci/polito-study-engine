# Script di avvio rapido per PoliTo Study Engine (Drive-first)
$OutputEncoding = [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()
$env:PYTHONIOENCODING = "utf-8"
$PythonExe = "C:\Users\edoar\AppData\Local\Programs\Python\Python311\python.exe"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir

Set-Location $ProjectRoot
if ($args.Count -eq 0) {
    & $PythonExe src/cli.py status
} else {
    & $PythonExe src/cli.py @args
}
