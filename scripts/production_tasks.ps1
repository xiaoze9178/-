$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
$taskRoot='C:\PaperDays'
if(-not(Test-Path -LiteralPath ($taskRoot+'\app\.env'))){throw 'Production configuration is missing.'}
$application=@'
$ErrorActionPreference='Stop'
Set-Location -LiteralPath C:\PaperDays\app
$taskLog='C:\PaperDays\logs\application.log'
if((Test-Path -LiteralPath $taskLog) -and (Get-Item -LiteralPath $taskLog).Length -gt 10MB){Move-Item -LiteralPath $taskLog -Destination ('C:\PaperDays\logs\application-'+[DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss')+'.log')}
$ErrorActionPreference='Continue'
& 'C:\PaperDays\runtime\python\python.exe' -u 'C:\PaperDays\app\run.py' >> $taskLog 2>&1
exit $LASTEXITCODE
'@
$backup=@'
$ErrorActionPreference='Stop'
Set-Location -LiteralPath C:\PaperDays\app
$ErrorActionPreference='Continue'
& 'C:\PaperDays\runtime\python\python.exe' 'C:\PaperDays\app\scripts\backup_database.py' >> 'C:\PaperDays\logs\backup.log' 2>&1
exit $LASTEXITCODE
'@
[IO.File]::WriteAllText($taskRoot+'\deployment\run-application.ps1',$application,(New-Object Text.UTF8Encoding($false)))
[IO.File]::WriteAllText($taskRoot+'\deployment\run-backup.ps1',$backup,(New-Object Text.UTF8Encoding($false)))
& icacls.exe $taskRoot /grant '*S-1-5-19:RX' | Out-Null
foreach($taskFolder in @('app','runtime','deployment')){
    & icacls.exe ($taskRoot+'\'+$taskFolder) /grant '*S-1-5-19:(OI)(CI)RX' | Out-Null
    if($LASTEXITCODE -ne 0){throw 'Read permissions failed.'}
}
foreach($taskFolder in @('app\instance','logs','backups')){
    & icacls.exe ($taskRoot+'\'+$taskFolder) /grant '*S-1-5-19:(OI)(CI)M' | Out-Null
    if($LASTEXITCODE -ne 0){throw 'Data permissions failed.'}
}
$taskPrincipal=New-ScheduledTaskPrincipal -UserId 'S-1-5-19' -LogonType ServiceAccount -RunLevel Limited
$taskSettings=New-ScheduledTaskSettingsSet -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero) -StartWhenAvailable -MultipleInstances IgnoreNew
$taskAction=New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File C:\PaperDays\deployment\run-application.ps1' -WorkingDirectory 'C:\PaperDays\app'
$taskTrigger=New-ScheduledTaskTrigger -AtStartup
$taskTrigger.Delay='PT45S'
if(Get-ScheduledTask -TaskName 'PaperDaysApplication' -ErrorAction SilentlyContinue){throw 'Application task already exists.'}
Register-ScheduledTask -TaskName 'PaperDaysApplication' -Action $taskAction -Trigger $taskTrigger -Principal $taskPrincipal -Settings $taskSettings -Description 'Paper Days loopback application; HTTPS provided by existing Caddy.' | Out-Null
$backupAction=New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File C:\PaperDays\deployment\run-backup.ps1' -WorkingDirectory 'C:\PaperDays\app'
$backupSettings=New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes 15) -StartWhenAvailable -MultipleInstances IgnoreNew -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 5)
Register-ScheduledTask -TaskName 'PaperDaysDailyBackup' -Action $backupAction -Trigger (New-ScheduledTaskTrigger -Daily -At '03:30') -Principal $taskPrincipal -Settings $backupSettings -Description 'Paper Days consistent database snapshot with SHA256.' | Out-Null
Start-ScheduledTask -TaskName 'PaperDaysApplication'
Start-ScheduledTask -TaskName 'PaperDaysDailyBackup'
Get-ScheduledTask -TaskName PaperDaysApplication,PaperDaysDailyBackup | Select-Object TaskName,State | ConvertTo-Json -Compress
