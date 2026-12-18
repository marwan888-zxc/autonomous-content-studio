# Installs the HQ daemon as a per-user logon task (no admin needed) and starts it now.
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$pyw = Join-Path (Split-Path (Get-Command python).Source) 'pythonw.exe'
$action = New-ScheduledTaskAction -Execute $pyw -Argument "`"$root\daemon.py`"" -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit (New-TimeSpan -Days 0)
Register-ScheduledTask -TaskName 'ByteTalesHQ' -Action $action -Trigger $trigger -Settings $settings -Description 'Byte Tales HQ daemon (autopilot)' -Force | Out-Null
Start-ScheduledTask -TaskName 'ByteTalesHQ'
Write-Output "installed + started: $pyw $root\daemon.py"
