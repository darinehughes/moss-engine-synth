param([string]$PythonExecutable)

# Explicitly invoked helper. Writes only one shortcut beside MES, never launches
# the application, and never writes to Desktop, Start Menu, or registry settings.
$ErrorActionPreference = 'Stop'
$appDirectory = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$entryPath = Join-Path $appDirectory 'mes.py'
$iconPath = Join-Path $appDirectory 'art\moss-engine.ico'
$shortcutPath = Join-Path $appDirectory 'Moss Engine Synth.lnk'
if (-not (Test-Path -LiteralPath $entryPath -PathType Leaf) -or -not (Test-Path -LiteralPath $iconPath -PathType Leaf)) {
    throw 'Keep this helper inside the complete MES application folder.'
}
if (-not $PythonExecutable) {
    $pythonCommand = Get-Command python.exe -CommandType Application -All -ErrorAction SilentlyContinue |
        Where-Object { $_.Source -notlike '*\Microsoft\WindowsApps\*' } | Select-Object -First 1
    if (-not $pythonCommand) {
        throw 'Python was not found. Run this helper with -PythonExecutable followed by the installed python.exe path.'
    }
    $PythonExecutable = $pythonCommand.Source
}
if (-not (Test-Path -LiteralPath $PythonExecutable -PathType Leaf)) {
    throw 'The selected Python executable does not exist.'
}
$pythonwPath = (& $PythonExecutable -c "import pathlib,sys; print(pathlib.Path(sys.executable).with_name('pythonw.exe'))" | Select-Object -Last 1)
if ($LASTEXITCODE -ne 0 -or -not $pythonwPath -or -not (Test-Path -LiteralPath $pythonwPath -PathType Leaf)) {
    throw 'pythonw.exe was not found beside the selected Python interpreter. Use Launch MES.cmd instead.'
}
$shellObject = $shortcutObject = $null
try {
    $shellObject = New-Object -ComObject WScript.Shell
    $shortcutObject = $shellObject.CreateShortcut($shortcutPath)
    $shortcutObject.TargetPath = $pythonwPath
    $shortcutObject.Arguments = '"' + $entryPath + '"'
    $shortcutObject.WorkingDirectory = $appDirectory
    $shortcutObject.IconLocation = $iconPath + ',0'
    $shortcutObject.Description = 'Moss Engine Synth - Powered by MOSS'
    $shortcutObject.WindowStyle = 1
    $shortcutObject.Save()
} finally {
    foreach ($comObject in @($shortcutObject, $shellObject)) {
        if ($null -ne $comObject -and [Runtime.InteropServices.Marshal]::IsComObject($comObject)) {
            [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($comObject)
        }
    }
}
if (-not (Test-Path -LiteralPath $shortcutPath -PathType Leaf)) {
    throw 'The local MES shortcut could not be saved.'
}
Write-Output $shortcutPath
