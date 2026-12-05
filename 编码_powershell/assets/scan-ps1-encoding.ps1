# List .ps1 files that PowerShell 5.1 reads with the wrong encoding.
# 5.1 decodes a BOM-less file as the ANSI code page; 7 as UTF-8.
# Usage: .\scan-ps1-encoding.ps1 -Path D:\script [-All]

param([string]$Path = '.', [switch]$All)

$n = 0; $bom = 0; $listed = @()
Get-ChildItem -LiteralPath $Path -Recurse -File -Filter *.ps1 -ErrorAction SilentlyContinue | ForEach-Object {
    $n++
    $b = [IO.File]::ReadAllBytes($_.FullName)
    $u8  = $b.Length -ge 3 -and $b[0] -eq 0xEF -and $b[1] -eq 0xBB -and $b[2] -eq 0xBF
    $u16 = $b.Length -ge 2 -and (($b[0] -eq 0xFF -and $b[1] -eq 0xFE) -or ($b[0] -eq 0xFE -and $b[1] -eq 0xFF))
    $kind = if ($u16) { 'utf16-BOM' } elseif ($u8) { 'utf8-BOM' } else { 'no-BOM' }
    if ($kind -ne 'no-BOM') { $bom++ }
    $nonAscii = $false
    for ($i = 0; $i -lt $b.Length; $i++) { if ($b[$i] -gt 0x7F) { $nonAscii = $true; break } }
    if ($nonAscii -and ($All -or $kind -eq 'no-BOM')) {
        $listed += '{0}  {1}' -f $kind, $_.FullName
    }
}
'{0} .ps1 scanned, {1} with a BOM, {2} listed' -f $n, $bom, $listed.Count
$listed
