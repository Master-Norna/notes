# probe-env.ps1 - Why a variable set with setx is invisible in the current window.
#
# Walks the three layers (Machine / User registry vs the Process environment block),
# writes through both paths (setx and the .NET API), shows that the current process
# and its children never see the value, then fixes the CURRENT session only by
# copying the User-layer value into the Process block. HKCU only, self-cleaning.
#
# Run in both shells:
#   powershell -NoProfile -ExecutionPolicy Bypass -File probe-env.ps1 -Tag 51
#   pwsh -NoProfile -File probe-env.ps1 -Tag 7
param([string]$Tag = 'x')
$name = 'YAN_PROBE_SETX_' + $Tag
Write-Output ("Shell: " + $PSVersionTable.PSVersion.ToString() + " (" + $PSVersionTable.PSEdition + ")")
Write-Output ("Var: " + $name)

function Show($when) {
    $m = [Environment]::GetEnvironmentVariable($name, 'Machine')
    $u = [Environment]::GetEnvironmentVariable($name, 'User')
    $p = [Environment]::GetEnvironmentVariable($name, 'Process')
    $inEnv = Test-Path ("Env:\" + $name)
    Write-Output ($when.PadRight(18) + "Machine=[" + $m + "] User=[" + $u + "] Process=[" + $p + "] Env-Drive=[" + $inEnv + "]")
}

function ChildCmd {
    $child = cmd /c "echo [%$name%]"
    Write-Output ("  child cmd.exe sees: " + $child)
}

Show 'Before'

# Path 1: the .NET API, user scope. Lands in HKCU\Environment, nowhere else.
[Environment]::SetEnvironmentVariable($name, 'from-api', 'User')
Show 'AfterApiSet'
ChildCmd
if (Get-Command python -ErrorAction SilentlyContinue) {
    $pv = & python -c "import os,sys; print(os.environ.get(sys.argv[1],'ABSENT'))" $name
    Write-Output ("  child python os.environ: " + $pv)
} else {
    Write-Output "  child python os.environ: (python not on PATH, skipped)"
}

# Path 2: setx. Capture its message; decode native output as GBK (936) first so a
# zh-CN setx message survives the pipe, then restore the original encoding.
$origEnc = $null
try { $origEnc = [Console]::OutputEncoding; [Console]::OutputEncoding = [Text.Encoding]::GetEncoding(936) } catch { }
$setxOut = & setx $name 'from-setx' 2>&1
try { if ($origEnc) { [Console]::OutputEncoding = $origEnc } } catch { }
Write-Output ("  setx said: " + (($setxOut | ForEach-Object { "$_" }) -join ' ') + " (exit=" + $LASTEXITCODE + ")")
Show 'AfterSetx'
$regline = & reg query 'HKCU\Environment' /v $name 2>&1 | Where-Object { "$_" -match [regex]::Escape($name) }
if ($regline) { Write-Output ("  registry: " + (("$regline" | ForEach-Object { $_.Trim() }) -replace '\s+', ' ')) }
ChildCmd

# Fix for the CURRENT session only: copy the User-layer value into the Process block.
[Environment]::SetEnvironmentVariable($name, [Environment]::GetEnvironmentVariable($name, 'User'), 'Process')
Show 'AfterProcessFix'
ChildCmd

# Cleanup. reg delete works in both shells: PS7 binds $null in the .NET call as an
# empty string (leaves an empty REG_SZ behind), 5.1 deletes properly. Verified both.
reg delete 'HKCU\Environment' /v $name /f 2>&1 | Out-Null
Show 'AfterCleanup'
& reg query 'HKCU\Environment' /v $name 2>&1 | Out-Null
if ($LASTEXITCODE -ne 0) { Write-Output "  registry clean: yes" } else { Write-Output "  registry clean: NO" }
