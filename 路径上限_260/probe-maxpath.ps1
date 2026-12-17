# Reproduce every number in the 260-char path-limit note (zh/en) on one machine.
# Creates a deep tree + a 259/260 boundary pair under %TEMP%, then has each tool
# touch an over-length path, then cleans up. ASCII-only. No admin needed.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File probe-maxpath.ps1   # 5.1
#   pwsh        -NoProfile             -File probe-maxpath.ps1              # 7
#
# Read-only registry probe; everything it writes/deletes stays under %TEMP%.
$ErrorActionPreference = 'Continue'
Write-Output ("PS      = " + $PSVersionTable.PSVersion.ToString())
Write-Output ("git     = " + (git --version))
Write-Output ("node    = " + (node --version))
Write-Output ("python  = " + (python --version))
$rp = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem' -Name LongPathsEnabled -ErrorAction SilentlyContinue
Write-Output ("LongPathsEnabled = " + $rp.LongPathsEnabled)

$root = Join-Path $env:TEMP 'yan-maxpath'
cmd /c ('rmdir /s /q "\\?\' + $root + '"') 2>$null
Remove-Item $root -Recurse -Force -ErrorAction SilentlyContinue

# ---- helper scripts (written to %TEMP%, ASCII) ----
$build = @'
import os, sys
root = sys.argv[1]
LP = "\\\\?\\"                      # the \\?\ long-path prefix
p = root
for i in range(60):
    p = os.path.join(p, "d%02d" % i)
os.makedirs(LP + p, exist_ok=True)
deepfile = os.path.join(p, "f.txt")
with open(LP + deepfile, "w") as f:
    f.write("deep")
b = os.path.join(root, "b")
os.makedirs(LP + b, exist_ok=True)
out = {"ROOT": root, "DEEPDIR": p, "DEEPFILE": deepfile}
for target in (259, 260):
    n = target - len(b) - 1
    full = os.path.join(b, "x" * n)
    assert len(full) == target, (len(full), target)
    with open(LP + full, "w") as f:
        f.write("ok")
    out["F%d" % target] = full
for k, v in out.items():
    print("%s=%s" % (k, v))
print("DEEPFILE_LEN=%d" % len(deepfile))
'@
$reader = @'
import sys
mode, path = sys.argv[1], sys.argv[2]
try:
    if mode == "lp":
        path = "\\\\?\\" + path
    print("OK:", open(path).read())
except Exception as e:
    print("FAIL:", type(e).__name__, str(e)[:70])
'@
$buildPath = Join-Path $env:TEMP 'yan-maxpath-build.py'
$readerPath = Join-Path $env:TEMP 'yan-maxpath-reader.py'
$build | Set-Content -Path $buildPath -Encoding ASCII
$reader | Set-Content -Path $readerPath -Encoding ASCII

$kv = @{}
python $buildPath $root | ForEach-Object {
    if ($_ -match '^([A-Z0-9_]+)=(.*)$') { $kv[$matches[1]] = $matches[2] }
}
$deepfile = $kv['DEEPFILE']; $deepdir = $kv['DEEPDIR']
Write-Output ("deep file len = " + $kv['DEEPFILE_LEN'] + "  (created via \\?\)")

Write-Output '--- boundary: python plain open at 259 / 260 ---'
Write-Output ("259: " + (python $readerPath plain $kv['F259']))
Write-Output ("260: " + (python $readerPath plain $kv['F260']))

Write-Output '--- deep file (287 chars), plain vs \\?\ ---'
Write-Output ("python plain : " + (python $readerPath plain $deepfile))
Write-Output ("python \\?\    : " + (python $readerPath lp $deepfile))
try { Write-Output (".NET plain : OK: " + [System.IO.File]::ReadAllText($deepfile)) }
catch { Write-Output (".NET plain : FAIL: " + $_.Exception.InnerException.Message.Split("`n")[0]) }
try { Write-Output (".NET \\?\   : OK: " + [System.IO.File]::ReadAllText('\\?\' + $deepfile)) }
catch { Write-Output (".NET \\?\  : FAIL: " + $_.Exception.InnerException.Message) }
cmd /c ('dir /b "' + $deepdir + '"') 2>&1 | ForEach-Object { Write-Output ("cmd dir    : " + $_) }
node -e "try{console.log('node read  : OK:',require('fs').readFileSync(process.argv[1],'utf8'))}catch(e){console.log('node read  : FAIL:',e.code)}" $deepfile

Write-Output '--- Remove-Item on the deep tree ---'
try { Remove-Item $root -Recurse -Force -ErrorAction Stop; Write-Output 'Remove-Item plain : OK (unexpected)' }
catch { Write-Output ('Remove-Item plain : FAIL: ' + $_.Exception.Message.Split("`n")[0]) }

Write-Output '--- git clone into deep dir ---'
$bare = Join-Path $env:TEMP 'yan-maxpath-bare'
$tmp = Join-Path $env:TEMP 'yan-maxpath-tmp'
Remove-Item $bare, $tmp -Recurse -Force -ErrorAction SilentlyContinue
git init -q --bare $bare 2>$null
git init -q $tmp 2>$null
git -C $tmp config user.email t@t; git -C $tmp config user.name t
Set-Content (Join-Path $tmp 'r.txt') 'x'
git -C $tmp add -A 2>$null; git -C $tmp commit -qm init 2>$null
git -C $tmp push -q $bare HEAD:refs/heads/main 2>$null
$d1 = $deepdir + '\c1'
git clone $bare $d1 2>&1 | ForEach-Object { Write-Output ('default      : ' + $_) }
Write-Output ('default exit = ' + $LASTEXITCODE)
$cfg = Join-Path $env:TEMP 'yan-maxpath-gitconfig'
Set-Content -Path $cfg -Value "[core]`n`tlongpaths = true`n" -Encoding ASCII
$env:GIT_CONFIG_GLOBAL = $cfg
$d2 = $deepdir + '\c2'
git clone $bare $d2 2>&1 | ForEach-Object { Write-Output ('longpaths    : ' + $_) }
Write-Output ('longpaths exit = ' + $LASTEXITCODE + '  r.txt exists = ' + (Test-Path ($d2 + '\r.txt')))
$short = Join-Path $env:TEMP 'yan-maxpath-short'
Remove-Item $short -Recurse -Force -ErrorAction SilentlyContinue
git clone $bare $short 2>&1 | Out-Null
Write-Output ('short+longpaths: exit = ' + $LASTEXITCODE + '  r.txt exists = ' + (Test-Path (Join-Path $short 'r.txt')))
Remove-Item Env:GIT_CONFIG_GLOBAL

# ---- cleanup (deep paths need the \\?\ prefix) ----
Write-Output '--- cleanup ---'
Remove-Item -LiteralPath ('\\?\' + $root) -Recurse -Force -ErrorAction SilentlyContinue
cmd /c ('rmdir /s /q "\\?\' + $bare + '"') 2>$null
cmd /c ('rmdir /s /q "\\?\' + $tmp + '"') 2>$null
cmd /c ('rmdir /s /q "\\?\' + $short + '"') 2>$null
Remove-Item $bare, $tmp, $short -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item $buildPath, $readerPath, $cfg -ErrorAction SilentlyContinue
Write-Output ('root still exists = ' + (Test-Path $root))
Write-Output 'done'