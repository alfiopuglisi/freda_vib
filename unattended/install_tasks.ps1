# Registers the VIB supervisor in Windows Task Scheduler (run once, by the operator, in a normal PowerShell).
#   .\install_tasks.ps1 -Plan C:\Users\marco\freda_runs\VIB-001\<run>\run_plan.json
# Trigger: at log-on of the current user and every 5 minutes; the supervisor exits at once if it is
# already running, so the repetition only restarts it after a crash or a reboot.
# After a reboot the user must be logged on (VPN and the shared drive start with the session):
# enable automatic log-on, or log on remotely, for the run to resume.
# Remove with:  Unregister-ScheduledTask -TaskName 'FREDA VIB supervisor' -Confirm:$false
param([Parameter(Mandatory = $true)][string]$Plan)
$py = 'C:\Users\marco\miniforge3\pythonw.exe'   # no console window
$sup = 'C:\Users\marco\freda_runs\tools\supervisor.py'
$action = New-ScheduledTaskAction -Execute $py -Argument "`"$sup`" `"$Plan`"" -WorkingDirectory 'C:\Users\marco\freda_runs\tools'
$t1 = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$t2 = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 5)
$set = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
       -ExecutionTimeLimit (New-TimeSpan -Days 7) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName 'FREDA VIB supervisor' -Action $action -Trigger $t1, $t2 -Settings $set `
       -Description 'Keeps the FREDA vibration recorders and AVR cycles alive (freda_runs\tools)' -Force
