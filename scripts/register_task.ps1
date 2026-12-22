# Registra un'attività pianificata in Windows Task Scheduler per aggiornare i compendi ogni giorno alle 21:00
$TaskName = "PolitoStudyEngineBuild"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$WorkingDirectory = Split-Path -Parent $ScriptDir
$ScriptPath = Join-Path $WorkingDirectory "src\cli.py"

$pyLauncher = Get-Command py -ErrorAction SilentlyContinue
if ($pyLauncher) {
    $Execute = $pyLauncher.Source
    $Argument = "-3.11 `"$ScriptPath`" build"
} else {
    $pyExe = Get-Command python -ErrorAction SilentlyContinue
    if (-not $pyExe) { throw "Python 3.11+ non trovato nel PATH." }
    $Execute = $pyExe.Source
    $Argument = "`"$ScriptPath`" build"
}

$Action = New-ScheduledTaskAction -Execute $Execute -Argument $Argument -WorkingDirectory $WorkingDirectory
$Trigger = New-ScheduledTaskTrigger -Daily -At 21:00
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Description "Generazione automatica giornaliera dei compendi PoliTo da Google Drive" -Force
Write-Host "[OK] Attività '$TaskName' registrata in Windows Task Scheduler (ogni giorno alle 21:00)."
