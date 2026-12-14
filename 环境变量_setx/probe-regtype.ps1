# probe-regtype.ps1 - What setx actually writes into HKCU\Environment:
#   1. the registry value type (REG_SZ vs REG_EXPAND_SZ),
#   2. what happens to a literal %VAR% in the value (and the ~VAR~ escape),
#   3. the documented 1024-character limit (a 1100-char value).
# Also writes the same %-value through the .NET API, for contrast.
# HKCU only, self-cleaning. ASCII only.
#
# Run in both shells:
#   powershell -NoProfile -ExecutionPolicy Bypass -File probe-regtype.ps1 -Tag 51
#   pwsh -NoProfile -File probe-regtype.ps1 -Tag 7
param([string]$Tag = 'x')
$base = 'YAN_PROBE_RT_' + $Tag
Write-Output ("Shell: " + $PSVersionTable.PSVersion.ToString() + " (" + $PSVersionTable.PSEdition + ")")

# setx prints locale-dependent messages; decode as GBK (936) around the call.
function With936([scriptblock]$sb) {
    $orig = $null
    try { $orig = [Console]::OutputEncoding; [Console]::OutputEncoding = [Text.Encoding]::GetEncoding(936) } catch { }
    $out = & $sb 2>&1
    try { if ($orig) { [Console]::OutputEncoding = $orig } } catch { }
    return ($out | ForEach-Object { "$_" }) -join ' '
}

function RegShow($n) {
    $out = & reg query 'HKCU\Environment' /v $n 2>&1
    if ($LASTEXITCODE -ne 0) { return 'ABSENT' }
    $line = ($out | Where-Object { "$_" -match [regex]::Escape($n) }) | Select-Object -First 1
    if ($line) { return (("$line").Trim() -replace '\s+', ' ') }
    return 'ABSENT'
}

$names = @()

# 1. Plain value: what type does setx write?
$n1 = $base + '_PLAIN'; $names += $n1
$null = With936 { setx $n1 'plain-value' }
Write-Output ("plain      : " + (RegShow $n1))

# 2. Literal %COMSPEC% in the value, passed from PowerShell (PS does not expand %..%).
$n2 = $base + '_PCT'; $names += $n2
$null = With936 { setx $n2 '%COMSPEC%\probe' }
Write-Output ("pct-literal: " + (RegShow $n2))
$readBack = [Environment]::GetEnvironmentVariable($n2, 'User')
Write-Output ("  API reads back User: [" + $readBack + "]")

# 3. The ~VAR~ escape from the setx docs: store a literal %VAR% reference.
$n3 = $base + '_TILDE'; $names += $n3
$null = With936 { setx $n3 '~COMSPEC~\probe' }
Write-Output ("tilde-esc  : " + (RegShow $n3))

# 4. Same %-value through the .NET API: type and content, for contrast with setx.
$n4 = $base + '_API'; $names += $n4
[Environment]::SetEnvironmentVariable($n4, '%COMSPEC%\probe', 'User')
Write-Output ("api-pct    : " + (RegShow $n4))
$readBackApi = [Environment]::GetEnvironmentVariable($n4, 'User')
Write-Output ("  API reads back User: [" + $readBackApi + "]")

# 5. The 1024-character limit: hand setx 1100 chars, see what lands in the registry.
$n5 = $base + '_LONG'; $names += $n5
$long = 'a' * 1100
$msg = With936 { setx $n5 $long }
$code = $LASTEXITCODE
Write-Output ("long-1100  : setx said: " + $msg)
Write-Output ("  exit code: " + $code)
$stored = [Environment]::GetEnvironmentVariable($n5, 'User')
Write-Output ("  stored length: " + $stored.Length + " (asked 1100)")

# Cleanup
foreach ($n in $names) { reg delete 'HKCU\Environment' /v $n /f 2>&1 | Out-Null }
$left = @()
foreach ($n in $names) { if ((RegShow $n) -ne 'ABSENT') { $left += $n } }
if ($left.Count -eq 0) { Write-Output "cleanup: registry clean" } else { Write-Output ("cleanup: LEFTOVER " + ($left -join ',')) }
