param([string]$Root)
$shell = New-Object -ComObject WScript.Shell
$lnk = $shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'ANAR Sound.lnk'))
$lnk.TargetPath = Join-Path $Root '.venv\Scripts\pythonw.exe'
$lnk.Arguments = '"' + (Join-Path $Root 'main.py') + '"'
$lnk.WorkingDirectory = $Root
$lnk.IconLocation = (Join-Path $Root 'studio\icons\app.ico')
$lnk.Save()
