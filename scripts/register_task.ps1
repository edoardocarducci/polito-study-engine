# Registra un'attività pianificata in Windows Task Scheduler per aggiornare i compendi ogni giorno alle 21:00
$TaskName = "PolitoStudyEngineBuild"
$PythonExe = "C:\Users\edoar\AppData\Local\Programs\Python\Python311\python.exe"
$ScriptPath = "C:\Users\edoar\github\polito-study-engine\src\cli.py"
$WorkingDirectory = "C:\Users\edoar\github\polito-study-engine"

$Action = New-ScheduledTaskAction -Execute $PythonExe -Argument "$ScriptPath build" -WorkingDirectory $WorkingDirectory
$Trigger = New-ScheduledTaskTrigger -Daily -At 21:00
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Description "Generazione automatica giornaliera dei compendi PoliTo da Google Drive" -Force
Write-Host "[OK] Attività '$TaskName' registrata in Windows Task Scheduler (ogni giorno alle 21:00)."
