# Repro for the article "npm reports running-scripts-disabled on Windows".
# Shows that the bare name npm resolves to npm.ps1 (a script), that a
# Restricted child shell blocks it, and that npm.cmd still runs.
# ASCII only. Run under either shell:
#   powershell -NoProfile -ExecutionPolicy Bypass -File probe-npm.ps1 -Tag 51
#   pwsh         -NoProfile -File probe-npm.ps1 -Tag 7
# Expected on a normal dev machine:
#   Get-Command npm      -> ...\npm.ps1  (ExternalScript)
#   Get-Command npm -All -> npm.ps1, npm.cmd, npm (three files, one directory)
#   Restricted child:    npm -v exit=1 (scripts disabled), npm.cmd -v exit=0
#   RemoteSigned child:  npm -v exit=0 (the installed npm.ps1 has no MOTW here)
param([string]$Tag = 'x')
$shellExe = if ($PSVersionTable.PSEdition -eq 'Desktop') { 'powershell.exe' } else { 'pwsh' }
Write-Output ("Shell: " + $PSVersionTable.PSVersion.ToString())

Write-Output "--- Get-Command npm -All ---"
Get-Command npm -All -ErrorAction SilentlyContinue | ForEach-Object {
    Write-Output ("  " + $_.CommandType + " | " + $_.Source)
}
$n = Get-Command npm -ErrorAction SilentlyContinue
if ($n) { Write-Output ("bare npm -> " + $n.Source) } else { Write-Output "bare npm -> not on PATH" }
$nx = Get-Command npx -ErrorAction SilentlyContinue
if ($nx) { Write-Output ("bare npx -> " + $nx.Source) }

Write-Output "--- child shell under Restricted ---"
$o = & $shellExe -NoProfile -ExecutionPolicy Restricted -Command "npm -v" 2>&1 | Out-String
Write-Output ("npm     exit=" + $LASTEXITCODE + " out=" + ($o.Trim() -replace "`r`n", ' || '))
$o = & $shellExe -NoProfile -ExecutionPolicy Restricted -Command "npm.cmd -v" 2>&1 | Out-String
Write-Output ("npm.cmd exit=" + $LASTEXITCODE + " out=" + ($o.Trim() -replace "`r`n", ' || '))

Write-Output "--- child shell under RemoteSigned (this machine's policy) ---"
$o = & $shellExe -NoProfile -ExecutionPolicy RemoteSigned -Command "npm -v" 2>&1 | Out-String
Write-Output ("npm     exit=" + $LASTEXITCODE + " out=" + ($o.Trim() -replace "`r`n", ' || '))
