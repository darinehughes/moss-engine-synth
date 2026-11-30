#Requires -RunAsAdministrator
# Run from the distributed preview package, with the DAW closed.
$ErrorActionPreference = 'Stop'
$bundleName = 'MESNativePreview.vst3'
$source = Join-Path $PSScriptRoot $bundleName
$target = Join-Path $env:ProgramW6432 "Common Files\VST3\$bundleName"
if (-not [Environment]::Is64BitProcess) { throw 'Use 64-bit PowerShell.' }
if (Test-Path -LiteralPath $target) { throw "An existing preview is present at $target. No files were replaced." }
$binaryRelative = 'Contents\x86_64-win\MESNativePreview.vst3'
$sourceBinary = Join-Path $source $binaryRelative
$manifest = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'verification.json') -Raw | ConvertFrom-Json
$hash = (Get-FileHash -LiteralPath $sourceBinary -Algorithm SHA256).Hash
if ($hash -ne $manifest.binary_sha256) { throw 'Preview binary hash does not match the verified package.' }
$staging = Join-Path (Split-Path -Parent $target) ('.mes-preview-install-' + [guid]::NewGuid().ToString('N'))
Copy-Item -LiteralPath $source -Destination $staging -Recurse
if ((Get-FileHash -LiteralPath (Join-Path $staging $binaryRelative) -Algorithm SHA256).Hash -ne $hash) {
    throw "Staged binary verification failed; staging retained at $staging."
}
Move-Item -LiteralPath $staging -Destination $target
Write-Output "Installed marimba-only MES Native Preview at $target. Cakewalk has not been opened or rescanned."
