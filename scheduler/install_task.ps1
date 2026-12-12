# Windows: run scheduler/tick.py every 30 minutes (and at logon) while you are logged in.
#   powershell -ExecutionPolicy Bypass -File scheduler\install_task.ps1          (install / update)
#   Disable-ScheduledTask -TaskName 'AI Salesman tick'                             (pause it)
#   Unregister-ScheduledTask -TaskName 'AI Salesman tick' -Confirm:$false          (remove it)
$Repo   = Split-Path -Parent $PSScriptRoot
$Python = (Get-Command python -ErrorAction Stop).Source
$Action  = New-ScheduledTaskAction -Execute $Python -Argument "`"$Repo\scheduler\tick.py`"" -WorkingDirectory $Repo
$Every   = New-ScheduledTaskTrigger -Once -At (Get-Date).Date -RepetitionInterval (New-TimeSpan -Minutes 30)
$Logon   = New-ScheduledTaskTrigger -AtLogOn
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
            -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName 'AI Salesman tick' -Action $Action -Trigger @($Every, $Logon) -Settings $Settings `
    -Description 'AI Salesman for LinkedIn: Telegram poll + one Claude Code run inside working hours' -Force | Out-Null
Write-Output "Installed 'AI Salesman tick' (every 30 min). Test it: python scheduler\tick.py --dry-run"
