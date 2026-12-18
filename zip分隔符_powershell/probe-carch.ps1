# Compress-Archive entry separators + tar/python comparison. ASCII only.
param([string]$Tag = 'x')
Write-Output ("TAG=" + $Tag + " PSVersion=" + $PSVersionTable.PSVersion.ToString())

$root = Join-Path $env:TEMP ("yan-carch-" + $Tag)
if (Test-Path -LiteralPath $root) { Remove-Item -LiteralPath $root -Recurse -Force }
$sub = Join-Path $root 'sub'
$null = New-Item -ItemType Directory -Path (Join-Path $sub 'nested') -Force
'Sub'    | Set-Content -LiteralPath (Join-Path $sub 'a.txt')
'Nested' | Set-Content -LiteralPath (Join-Path $sub 'nested/b.txt')

Add-Type -AssemblyName System.IO.Compression.FileSystem

function Show-Entries([string]$zipPath) {
    $z = [System.IO.Compression.ZipFile]::OpenRead($zipPath)
    foreach ($e in $z.Entries) {
        $hasBs = $e.FullName.Contains('\')
        Write-Output ("  ENTRY=[" + $e.FullName + "] backslash=" + $hasBs)
    }
    $z.Dispose()
}

# 1) Compress-Archive on the directory itself
$zip1 = Join-Path $root 'dir.zip'
Compress-Archive -Path $sub -DestinationPath $zip1
Write-Output "Compress-Archive -Path <dir>:"
Show-Entries $zip1

# 2) Compress-Archive on the contents (wildcard)
$zip2 = Join-Path $root 'wild.zip'
Compress-Archive -Path (Join-Path $sub '*') -DestinationPath $zip2
Write-Output "Compress-Archive -Path <dir>\*:"
Show-Entries $zip2

# 3) bsdtar (system32 tar.exe) zip creation
$zip3 = Join-Path $root 'tar.zip'
Push-Location $root
& tar.exe -a -cf $zip3 sub
Pop-Location
Write-Output ("tar exit=" + $LASTEXITCODE)
Write-Output "tar.exe -a -cf (zip):"
Show-Entries $zip3

# 4) Python shutil.make_archive
$py = @'
import shutil, zipfile, os
root = os.path.join(os.environ["TEMP"], "yan-carch-@TAG@", "py")
shutil.make_archive(root, "zip", os.path.join(os.environ["TEMP"], "yan-carch-@TAG@"), "sub")
z = zipfile.ZipFile(root + ".zip")
for n in z.namelist():
    print("  ENTRY=[" + n + "] backslash=" + str("\\" in n))
'@
$py = $py.Replace('@TAG@', $Tag)
$pyFile = Join-Path $env:TEMP ("yan-carch-py-" + $Tag + ".py")
$py | Set-Content -LiteralPath $pyFile -Encoding ASCII
python $pyFile
Write-Output ("python exit=" + $LASTEXITCODE)

Write-Output ("ZIPPATH=" + $zip1)