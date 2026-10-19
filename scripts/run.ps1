# Script di avvio rapido per PoliTo Study Engine
param (
    [Parameter(Position=0)]
    [string]$Command = "status"
)

$OutputEncoding = [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()
$env:PYTHONIOENCODING = "utf-8"
$PythonExe = "C:\Users\edoar\AppData\Local\Programs\Python\Python311\python.exe"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir

Set-Location $ProjectRoot
& $PythonExe src/cli.py $Command
