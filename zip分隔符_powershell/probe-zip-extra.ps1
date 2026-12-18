# Extra checks for the zip-separator article:
#  (1) what bsdtar (tar.exe) shows when LISTING a 5.1-produced zip
#  (2) whether PowerShell 7's Expand-Archive recovers a tree from a 5.1 zip
# ASCII only. Run under both shells; tag distinguishes them.
param([string]$Tag = "x")

$ErrorActionPreference = "Stop"
$root = Join-Path ([System.IO.Path]::GetTempPath()) ("yan-zip-extra-" + $Tag)
if (Test-Path $root) { Remove-Item $root -Recurse -Force }
New-Item -ItemType Directory -Path $root | Out-Null

$src = Join-Path $root "src"
New-Item -ItemType Directory -Path (Join-Path $src "sub\nested") -Force | Out-Null
Set-Content -Path (Join-Path $src "sub\a.txt") -Value "a"
Set-Content -Path (Join-Path $src "sub\nested\b.txt") -Value "b"

$zip51 = Join-Path $root "out.zip"
Compress-Archive -Path (Join-Path $src "sub") -DestinationPath $zip51 -Force

Write-Host "shell=$($PSVersionTable.PSVersion) tag=$Tag"

# (1) bsdtar listing of the 5.1 zip
Write-Host "--- tar.exe -tf (bsdtar listing of 5.1 zip) ---"
& tar.exe -tf $zip51

# (2) Expand-Archive (this shell) unpacking the 5.1 zip
$dest = Join-Path $root "dest"
Expand-Archive -Path $zip51 -DestinationPath $dest -Force
Write-Host "--- Expand-Archive result (this shell) ---"
Get-ChildItem -Recurse $dest | ForEach-Object { $_.FullName.Substring($dest.Length) }

Remove-Item $root -Recurse -Force