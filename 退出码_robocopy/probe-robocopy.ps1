# robocopy exit codes: measured matrix for the article
# ASCII-only output (5.1 reads BOM-less UTF-8 as GBK). Run under 5.1 and 7:
#   powershell -NoProfile -ExecutionPolicy Bypass -File probe-robocopy.ps1
#   pwsh        -NoProfile                      -File probe-robocopy.ps1
# Writes and deletes only under %TEMP%\yan-rc.
$ErrorActionPreference = 'Continue'
$root = Join-Path $env:TEMP 'yan-rc'
$src  = Join-Path $root 'src'
$dst  = Join-Path $root 'dst'
Remove-Item $root -Recurse -Force -ErrorAction SilentlyContinue

$cv = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
Write-Output ("PS       : " + $PSVersionTable.PSVersion.ToString())
Write-Output ("OS build : " + $cv.CurrentBuildNumber + "." + $cv.UBR)

# --- quiet options shared by every run ---
$opts = @('/E', '/NFL', '/NDL', '/NJH', '/NJS', '/NP')

function Invoke-Robocopy {
    param([string]$Label, [string]$S, [string]$D, [string[]]$Extra = @())
    $rcArgs = @($S, $D) + $Extra + $opts
    & robocopy @rcArgs | Out-Null
    "{0,-46} exit={1}" -f $Label, $LASTEXITCODE
}

# --- layout: src has a.txt and sub\b.txt ---
New-Item -ItemType Directory -Path (Join-Path $src 'sub') -Force | Out-Null
Set-Content -Path (Join-Path $src 'a.txt')     -Value 'hello'
Set-Content -Path (Join-Path $src 'sub\b.txt') -Value 'world'

Write-Output ''
Write-Output '== exit code matrix =='
Invoke-Robocopy 'run1 first copy, dst new'        $src $dst
Invoke-Robocopy 'run2 rerun, nothing to do'       $src $dst
Set-Content -Path (Join-Path $dst 'extra.txt') -Value 'x'
Invoke-Robocopy 'run3 extra file at dst only'    $src $dst
Set-Content -Path (Join-Path $src 'a.txt') -Value 'hello v2'
Invoke-Robocopy 'run4 copied + extra present'    $src $dst
# mismatch: dst has a FILE named 'sub', src has a DIR named 'sub'
Remove-Item $dst -Recurse -Force
New-Item -ItemType Directory -Path $dst -Force | Out-Null
Set-Content -Path (Join-Path $dst 'sub') -Value 'i am a file'
Invoke-Robocopy 'run5 dst file vs src dir'       $src $dst
Invoke-Robocopy 'run6 source does not exist'     (Join-Path $root 'nope') $dst

Write-Output ''
Write-Output '== locked destination file, with the error text =='
Remove-Item $dst -Recurse -Force
& robocopy $src $dst /E /NFL /NDL /NJH /NJS /NP | Out-Null   # get dst in sync, exit 1
Set-Content -Path (Join-Path $src 'a.txt') -Value 'hello v3'
$lock = [System.IO.File]::Open((Join-Path $dst 'a.txt'), 'Open', 'ReadWrite', 'None')
$lockOut = Join-Path $root 'rc-locked.txt'
& robocopy $src $dst /E /NFL /NDL /NJH /NJS /NP /R:0 /W:0 1>$lockOut
Write-Output ("run7 dst a.txt locked, /R:0 /W:0          exit=" + $LASTEXITCODE)
$lock.Close()
Get-Content $lockOut | ForEach-Object { Write-Output ("  | " + $_.Trim()) }

& robocopy | Out-Null
Write-Output ("run8 no arguments, usage printed            exit=" + $LASTEXITCODE)

Write-Output ''
Write-Output '== which stream carries errors =='
$o = Join-Path $root 'rc-stdout.txt'
$e = Join-Path $root 'rc-stderr.txt'
robocopy (Join-Path $root 'nope') $dst /E /NFL /NDL /NJH /NJS /NP 1>$o 2>$e
Write-Output ("bad source: exit=" + $LASTEXITCODE +
    "  stdout bytes=" + (Get-Item $o).Length +
    "  stderr bytes=" + (Get-Item $e).Length)
if ((Get-Content $o -Raw) -match 'ERROR') { Write-Output 'stdout contains the ERROR line' }
if ((Get-Item $e).Length -eq 0) { Write-Output 'stderr is empty' }

Write-Output ''
Write-Output '== the CI check everyone writes =='
Remove-Item $dst -Recurse -Force
Invoke-Robocopy 'run9 successful fresh copy' $src $dst
$rc = $LASTEXITCODE
if ($rc -ne 0) { Write-Output '  PS  if ($LASTEXITCODE -ne 0) : BACKUP FAILED   <- wrong, copy succeeded' }
if ($rc -ge 8) { Write-Output '  PS  if ($LASTEXITCODE -ge 8) : BACKUP FAILED' } else { Write-Output '  PS  if ($LASTEXITCODE -ge 8) : BACKUP OK' }
Remove-Item $dst -Recurse -Force
cmd /c "robocopy $src $dst /E /NFL /NDL /NJH /NJS /NP >nul & if errorlevel 1 (echo   cmd if errorlevel 1 : FAILED, wrong - copy succeeded) else (echo   cmd if errorlevel 1 : OK)"
Remove-Item $dst -Recurse -Force
cmd /c "robocopy $src $dst /E /NFL /NDL /NJH /NJS /NP >nul & if errorlevel 8 (echo   cmd if errorlevel 8 : FAILED) else (echo   cmd if errorlevel 8 : OK)"

Write-Output ''
Write-Output '== /L dry-run keeps the exit-code meaning =='
$lOpts = @('/E', '/L', '/NFL', '/NDL', '/NJH', '/NJS', '/NP')
Remove-Item $dst -Recurse -Force -ErrorAction SilentlyContinue
& robocopy $src $dst @lOpts | Out-Null
Write-Output ("  L on fresh tree        exit=" + $LASTEXITCODE)
& robocopy $src $dst @lOpts | Out-Null
Write-Output ("  L again, nothing copied exit=" + $LASTEXITCODE)
& robocopy $src $dst @opts | Out-Null
Write-Output ("  real copy              exit=" + $LASTEXITCODE)
& robocopy $src $dst @lOpts | Out-Null
Write-Output ("  L after real copy      exit=" + $LASTEXITCODE)

Write-Output ''
Write-Output '== shell redirection encoding =='
$o2 = Join-Path $root 'rc-redir.txt'
robocopy (Join-Path $root 'nope') $dst /E 1>$o2 2>$null
$b = [System.IO.File]::ReadAllBytes($o2)
Write-Output ("  1> file bytes=" + $b.Length + " head=" + ($b[0..3] -join ','))

Remove-Item $root -Recurse -Force -ErrorAction SilentlyContinue
Write-Output ''
Write-Output 'cleaned up'