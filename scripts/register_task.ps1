# Registra un'attività pianificata in Windows Task Scheduler per eseguire la sincronizzazione ogni giorno alle 21:00
$TaskName = "PolitoStudyEngineSync"
$PythonExe = "C:\Users\edoar\AppData\Local\Programs\Python\Python311\python.exe"
$ScriptPath = "C:\Users\edoar\github\polito-study-engine\src\cli.py"
$WorkingDirectory = "C:\Users\edoar\github\polito-study-engine"

$Action = New-ScheduledTaskAction -Execute $PythonExe -Argument "$ScriptPath run" -WorkingDirectory $WorkingDirectory
$Trigger = New-ScheduledTaskTrigger -Daily -At 21:00
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Description "Sincronizzazione autonoma giornaliera materiali e lezioni PoliTo 1° semestre" -Force
Write-Host "[✓] Attività '$TaskName' registrata con successo in Windows Task Scheduler (Giornaliera ore 21:00)!"
