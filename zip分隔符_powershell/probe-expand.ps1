# Expand the 5.1-made and 7-made zips with Windows PowerShell 5.1 Expand-Archive;
# list what lands on disk (dir structure vs literal backslash names). ASCII only.
param([string]$Zip, [string]$Tag = 'x')
$dest = Join-Path $env:TEMP ("yan-exp-" + $Tag)
if (Test-Path -LiteralPath $dest) { Remove-Item -LiteralPath $dest -Recurse -Force }
Expand-Archive -LiteralPath $Zip -DestinationPath $dest
Write-Output ("ZIP=" + $Zip)
Get-ChildItem -LiteralPath $dest -Recurse -Force | ForEach-Object {
    Write-Output ("  [" + $_.FullName.Substring($dest.Length) + "] dir=" + $_.PSIsContainer)
}