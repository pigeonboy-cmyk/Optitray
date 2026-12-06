# Creates "OptiTray" in the current user's Start menu, pointing at the project's pythonw.exe.
param([Parameter(Mandatory = $true)][string]$Root)
$ErrorActionPreference = 'Stop'
$link = Join-Path ([Environment]::GetFolderPath('Programs')) 'OptiTray.lnk'
$shell = New-Object -ComObject WScript.Shell
$s = $shell.CreateShortcut($link)
$s.TargetPath = Join-Path $Root '.venv\Scripts\pythonw.exe'
$s.Arguments = '"' + (Join-Path $Root 'OptiTray.pyw') + '"'
$s.WorkingDirectory = $Root
$s.IconLocation = (Join-Path $Root 'optitray\assets\icon.ico') + ',0'
$s.Description = 'OptiTray optics calculators'
$s.Save()
Write-Output "Start menu shortcut: $link"
