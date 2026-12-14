# Repro for the MOTW half of the article: a script carrying Zone.Identifier
# (ZoneId=3, the "downloaded from the Internet" mark) is blocked under
# RemoteSigned with "not digitally signed", and Unblock-File lets it run.
# ASCII only. Run under either shell:
#   powershell -NoProfile -ExecutionPolicy Bypass -File probe-motw.ps1 -Tag 51
#   pwsh         -NoProfile -File probe-motw.ps1 -Tag 7
# Note: the ZoneId=3 line is what counts. A Zone.Identifier stream without
# it does NOT trigger the block (first version of this probe missed it).
# Changes nothing on the system: a temp directory is created and removed,
# and the policy change is Process-scope only (dies with this process).
param([string]$Tag = 'x')
$d = Join-Path $env:TEMP ("yan-motw-" + $Tag)
if (Test-Path -LiteralPath $d) { Remove-Item -LiteralPath $d -Recurse -Force }
New-Item -ItemType Directory -Path $d | Out-Null
$ps1 = Join-Path $d 'hello.ps1'
Set-Content -LiteralPath $ps1 -Value 'Write-Output ("OK-RAN")' -Encoding ASCII

Write-Output ("Shell: " + $PSVersionTable.PSVersion.ToString())
Write-Output ("EffectivePolicy(before): " + (Get-ExecutionPolicy))

# Step 1: process-scope RemoteSigned, no MOTW -> should run
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned -Force
Write-Output ("ProcessPolicy now: " + (Get-ExecutionPolicy))
$base = & $ps1
Write-Output ("Step1 no-MOTW under RemoteSigned: " + $base)

# Step 2: attach Zone.Identifier (ZoneId=3), like a browser download
$motw = "[ZoneTransfer]`r`nZoneId=3`r`nReferrerUrl=https://example.com/`r`nHostUrl=https://example.com/hello.ps1`r`n"
$ads = $ps1 + ':Zone.Identifier'
$how = 'none'
try {
    Set-Content -LiteralPath $ps1 -Value $motw -Stream Zone.Identifier -ErrorAction Stop
    $how = 'Set-Content -Stream'
} catch {
    try {
        [IO.File]::WriteAllText($ads, $motw)
        $how = 'IO.File.WriteAllText(ads-path)'
    } catch {
        $how = 'FAILED: ' + $_.Exception.Message
    }
}
Write-Output ("ADS write method: " + $how)
try {
    $chk = Get-Content -LiteralPath $ads -ErrorAction Stop
    Write-Output ("ADS first line: " + ($chk | Select-Object -First 1))
} catch {
    Write-Output ("ADS check: " + $_.Exception.Message)
}

# Step 3: run the MOTW file under RemoteSigned
try {
    $r = & $ps1
    Write-Output ("Step3 MOTW under RemoteSigned: RAN -> " + $r)
} catch {
    Write-Output "Step3 MOTW under RemoteSigned: BLOCKED"
    Write-Output ("  error: " + $_.Exception.Message)
}

# Step 4: Unblock-File, run again
Unblock-File -LiteralPath $ps1
try {
    $r = & $ps1
    Write-Output ("Step4 after Unblock-File: RAN -> " + $r)
} catch {
    Write-Output ("Step4 after Unblock-File: BLOCKED -> " + $_.Exception.Message)
}

Remove-Item -LiteralPath $d -Recurse -Force
