param(
    [Parameter(Mandatory = $true)][string]$OutputPath,
    [string]$BuildDirectory,
    [string]$Version = '0.0.0'
)

# Uses existing MSVC and Windows SDK only; never installs or downloads anything.
$ErrorActionPreference = 'Stop'
$appDirectory = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$OutputPath = [IO.Path]::GetFullPath($OutputPath)
if (-not $BuildDirectory) { $BuildDirectory = Join-Path ([IO.Path]::GetDirectoryName($OutputPath)) '.launcher-build' }
$BuildDirectory = [IO.Path]::GetFullPath($BuildDirectory)
$versionParts = @($Version.Split('.'))
if ($versionParts.Count -lt 2 -or $versionParts.Count -gt 4 -or ($versionParts | Where-Object { $_ -notmatch '^\d{1,5}$' -or [int]$_ -gt 65535 })) {
    throw 'Version must contain two to four numeric components from 0 to 65535.'
}
while ($versionParts.Count -lt 4) { $versionParts += '0' }
$fileVersion = $versionParts -join ','

$vsWherePath = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
$vsRoots = @()
if (Test-Path -LiteralPath $vsWherePath -PathType Leaf) {
    $vsRoots += @(& $vsWherePath -all -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath)
}
$vsRoots += @('C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools', 'C:\Program Files\Microsoft Visual Studio\18\Community')
$toolsets = foreach ($vsRoot in ($vsRoots | Select-Object -Unique)) {
    $msvcRoot = Join-Path $vsRoot 'VC\Tools\MSVC'
    if (Test-Path -LiteralPath $msvcRoot -PathType Container) {
        Get-ChildItem -LiteralPath $msvcRoot -Directory | Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName 'bin\Hostx64\x64\cl.exe') -PathType Leaf }
    }
}
$toolset = $toolsets | Sort-Object { [version]$_.Name } -Descending | Select-Object -First 1
if (-not $toolset) { throw 'An installed x64 MSVC C++ toolset is required. Nothing was installed.' }
$sdkRoot = Join-Path ${env:ProgramFiles(x86)} 'Windows Kits\10'
$sdks = Get-ChildItem -LiteralPath (Join-Path $sdkRoot 'Include') -Directory | Where-Object {
    (Test-Path -LiteralPath (Join-Path $sdkRoot "bin\$($_.Name)\x64\rc.exe") -PathType Leaf) -and
    (Test-Path -LiteralPath (Join-Path $sdkRoot "Lib\$($_.Name)\um\x64\kernel32.lib") -PathType Leaf)
}
$sdk = $sdks | Sort-Object { [version]$_.Name } -Descending | Select-Object -First 1
if (-not $sdk) { throw 'An installed Windows SDK with x64 libraries and resource compiler is required.' }
$compiler = Join-Path $toolset.FullName 'bin\Hostx64\x64\cl.exe'
$resourceCompiler = Join-Path $sdkRoot "bin\$($sdk.Name)\x64\rc.exe"
$includes = @((Join-Path $toolset.FullName 'include'), (Join-Path $sdk.FullName 'ucrt'), (Join-Path $sdk.FullName 'shared'), (Join-Path $sdk.FullName 'um'))
$libraries = @((Join-Path $toolset.FullName 'lib\x64'), (Join-Path $sdkRoot "Lib\$($sdk.Name)\ucrt\x64"), (Join-Path $sdkRoot "Lib\$($sdk.Name)\um\x64"))
[void][IO.Directory]::CreateDirectory($BuildDirectory)
[void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($OutputPath))
$resourcePath = Join-Path $BuildDirectory 'mes-launcher.rc'
$resourceOutput = Join-Path $BuildDirectory 'mes-launcher.res'
$objectPath = Join-Path $BuildDirectory 'mes-launcher.obj'
$manifestPath = Join-Path $BuildDirectory 'mes-launcher.manifest'
$iconPath = (Join-Path $appDirectory 'art\moss-engine.ico').Replace('\', '\\')
$manifestResourcePath = $manifestPath.Replace('\', '\\')
$manifest = @'
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">
  <trustInfo xmlns="urn:schemas-microsoft-com:asm.v3"><security><requestedPrivileges><requestedExecutionLevel level="asInvoker" uiAccess="false"/></requestedPrivileges></security></trustInfo>
  <application xmlns="urn:schemas-microsoft-com:asm.v3"><windowsSettings><longPathAware xmlns="http://schemas.microsoft.com/SMI/2016/WindowsSettings">true</longPathAware></windowsSettings></application>
</assembly>
'@
[IO.File]::WriteAllText($manifestPath, $manifest, [Text.UTF8Encoding]::new($false))
$resource = @"
#include <windows.h>
1 ICON "$iconPath"
1 RT_MANIFEST "$manifestResourcePath"
1 VERSIONINFO
 FILEVERSION $fileVersion
 PRODUCTVERSION $fileVersion
 FILEFLAGSMASK 0x3fL
 FILEFLAGS 0
 FILEOS VOS_NT_WINDOWS32
 FILETYPE VFT_APP
BEGIN
 BLOCK "StringFileInfo"
 BEGIN
  BLOCK "040904b0"
  BEGIN
   VALUE "FileDescription", "Moss Engine Synth"
   VALUE "FileVersion", "$Version"
   VALUE "InternalName", "Moss Engine Synth"
   VALUE "OriginalFilename", "Moss Engine Synth.exe"
   VALUE "ProductName", "Moss Engine Synth"
   VALUE "ProductVersion", "$Version"
  END
 END
 BLOCK "VarFileInfo"
 BEGIN
  VALUE "Translation", 0x409, 1200
 END
END
"@
[IO.File]::WriteAllText($resourcePath, $resource, [Text.UTF8Encoding]::new($false))
$resourceArgs = @('/nologo', '/c65001', "/fo$resourceOutput")
foreach ($includePath in $includes) { $resourceArgs += @('/I', $includePath) }
& $resourceCompiler @resourceArgs $resourcePath
if ($LASTEXITCODE -ne 0) { throw "Resource compilation failed ($LASTEXITCODE)." }
$compileArgs = @('/nologo', '/O1', '/MT', '/W4', '/WX', '/utf-8', '/DUNICODE', '/D_UNICODE', "/Fo$objectPath", "/Fe$OutputPath")
foreach ($includePath in $includes) { $compileArgs += "/I$includePath" }
$compileArgs += @((Join-Path $PSScriptRoot 'launcher.c'), $resourceOutput, '/link', '/SUBSYSTEM:WINDOWS', '/MACHINE:X64', '/DYNAMICBASE', '/NXCOMPAT', '/HIGHENTROPYVA', '/MANIFEST:NO')
foreach ($libraryPath in $libraries) { $compileArgs += "/LIBPATH:$libraryPath" }
$compileArgs += @('kernel32.lib', 'shell32.lib', 'user32.lib')
& $compiler @compileArgs
if ($LASTEXITCODE -ne 0) { throw "Launcher compilation failed ($LASTEXITCODE)." }
$buildInfo = @{compiler=$compiler; includes=$includes; libraries=$libraries; executable=$OutputPath; architecture='x64'; version=$Version; sdk=$sdk.Name; toolset=$toolset.Name}
$buildInfo | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath (Join-Path $BuildDirectory 'launcher-build.json') -Encoding UTF8
Write-Output "Built native x64 launcher: $OutputPath"
