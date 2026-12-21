$ErrorActionPreference = 'Stop'
$task = 'SeSAC-Day12-Discord-0900'
$uv = (Get-Command uv.exe).Source
$action = New-ScheduledTaskAction -Execute $uv -Argument 'run python daily_alert.py --send' -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -Daily -At '09:00'
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes 5)
Register-ScheduledTask -TaskName $task -Action $action -Trigger $trigger -Settings $settings -Description 'SeSAC study Discord daily alert'
Get-ScheduledTaskInfo -TaskName $task | Select-Object TaskName,NextRunTime
