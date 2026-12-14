# Repro for the resolution half of the article: within ONE PATH directory a
# .ps1 wins over a .cmd even though PATHEXT has no .PS1; across directories
# the earlier PATH directory wins. This is why `npm` can land on npm.ps1.
# ASCII only. Run under either shell:
#   powershell -NoProfile -ExecutionPolicy Bypass -File probe-precedence.ps1 -Tag 51
#   pwsh         -NoProfile -File probe-precedence.ps1 -Tag 7
# Cases:
#   1) foo.ps1 + foo.cmd in the same directory      -> foo.ps1 wins
#   2) foo.cmd in an earlier dir, foo.ps1 later     -> foo.cmd wins (dir order)
#   3) foo.ps1 in an earlier dir, foo.cmd later     -> foo.ps1 wins (dir order)
# Each case runs in a child shell with a fresh PATH, so no command cache.
# Nothing on the system changes; temp dirs are removed at the end.
param([string]$Tag = 'x')
$shellExe = if ($PSVersionTable.PSEdition -eq 'Desktop') { 'powershell.exe' } else { 'pwsh' }
$origPath = $env:PATH

$dirCmd  = Join-Path $env:TEMP ("yan-prec-cmd-"  + $Tag)   # holds foo.cmd
$dirPs1  = Join-Path $env:TEMP ("yan-prec-ps1-"  + $Tag)   # holds foo.ps1
$dirSame = Join-Path $env:TEMP ("yan-prec-same-" + $Tag)   # holds both
foreach ($d in @($dirCmd, $dirPs1, $dirSame)) {
    if (Test-Path -LiteralPath $d) { Remove-Item -LiteralPath $d -Recurse -Force }
    New-Item -ItemType Directory -Path $d | Out-Null
}
Set-Content -LiteralPath (Join-Path $dirCmd 'foo.cmd') -Value '@echo FROM-CMD' -Encoding ASCII
Set-Content -LiteralPath (Join-Path $dirPs1 'foo.ps1') -Value 'Write-Output FROM-PS1' -Encoding ASCII
Set-Content -LiteralPath (Join-Path $dirSame 'foo.cmd') -Value '@echo FROM-CMD' -Encoding ASCII
Set-Content -LiteralPath (Join-Path $dirSame 'foo.ps1') -Value 'Write-Output FROM-PS1' -Encoding ASCII

Write-Output ("Shell: " + $PSVersionTable.PSVersion.ToString())
Write-Output ("PATHEXT contains .PS1? " + (($env:PATHEXT -split ';') -contains '.PS1'))

function Probe([string]$label, [string]$prefix) {
    $env:PATH = $prefix + ';' + $script:origPath
    $o = & $script:shellExe -NoProfile -ExecutionPolicy Bypass -Command "
        (Get-Command foo).Source
        (foo | Out-String).Trim()
    " 2>&1 | Out-String
    Write-Output ($label + " -> " + ($o.Trim() -replace "`r`n", ' || '))
}

Probe 'case1 same dir      ' ($dirSame)
Probe 'case2 cmd-dir first ' ($dirCmd + ';' + $dirPs1)
Probe 'case3 ps1-dir first ' ($dirPs1 + ';' + $dirCmd)

$env:PATH = $origPath
Remove-Item -LiteralPath $dirCmd, $dirPs1, $dirSame -Recurse -Force
