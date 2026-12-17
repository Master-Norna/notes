# Extract the three probe zips with every tool that has a column in the article's
# matrix, and print the on-disk filename codepoints (so the result is readable
# regardless of console encoding).
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File probe-zip-extract.ps1   # 5.1
#   pwsh        -NoProfile             -File probe-zip-extract.ps1               # 7
#
# Prerequisite: run probe-zip-build.py first (or pass -ZipDir to an existing dir).
param([string]$ZipDir)
$ErrorActionPreference = 'Continue'

if (-not $ZipDir) {
    $ZipDir = Join-Path $env:TEMP 'yan-zip-probe'
}
if (-not (Test-Path $ZipDir)) {
    Write-Output ("zip dir not found: " + $ZipDir + "  (run probe-zip-build.py first)")
    exit 1
}
Write-Output ("PS      = " + $PSVersionTable.PSVersion.ToString())
Write-Output ("zip dir = " + $ZipDir)

$base = Join-Path $env:TEMP ('yan-zip-out-' + $PSVersionTable.PSVersion.Major + '-' + (Get-Date -Format 'HHmmss'))
New-Item -ItemType Directory -Path $base -Force | Out-Null

function Show-Names($dir, $label) {
    Get-ChildItem $dir -Recurse -File -ErrorAction SilentlyContinue | ForEach-Object {
        $cps = -join ([int[]][char[]]$_.Name | ForEach-Object { 'U+{0:X4} ' -f $_ })
        Write-Output ("  " + $label.PadRight(22) + $_.Name + "   " + $cps.Trim())
    }
}

$shell = New-Object -ComObject Shell.Application   # Explorer's zip namespace

foreach ($zip in 'gbk-noflag', 'utf8-flag', 'utf8-noflag') {
    $zp = Join-Path $ZipDir ($zip + '.zip')
    if (-not (Test-Path $zp)) { Write-Output ("missing " + $zp); continue }
    Write-Output ("[" + $zip + ".zip]")

    # 1) Expand-Archive (this shell's .NET)
    $d1 = Join-Path $base ($zip + '-expand')
    Expand-Archive -Path $zp -DestinationPath $d1 -Force
    Show-Names $d1 'Expand-Archive'

    # 2) tar (bsdtar / libarchive)
    $d2 = Join-Path $base ($zip + '-tar')
    New-Item -ItemType Directory -Path $d2 -Force | Out-Null
    tar -xf $zp -C $d2 2>&1 | Out-Null
    Show-Names $d2 'tar -xf'

    # 3) Explorer (shell COM CopyHere; same decoding as double-click / Extract All)
    $d3 = Join-Path $base ($zip + '-explorer')
    New-Item -ItemType Directory -Path $d3 -Force | Out-Null
    try {
        $shell.NameSpace($d3).CopyHere($shell.NameSpace($zp).Items(), 0x14)
        Start-Sleep -Milliseconds 800
        Show-Names $d3 'Explorer (COM)'
    } catch {
        Write-Output ('  Explorer (COM)         FAILED: ' + $_.Exception.Message)
    }
    Write-Output ''
}
Write-Output ("output base = " + $base)