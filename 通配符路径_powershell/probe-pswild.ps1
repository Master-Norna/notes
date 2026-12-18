# probe-pswild.ps1 -- PowerShell path-wildcard probe: [ ] in -Path. ASCII only.
# Two failure scenarios plus three follow-ups:
#   A) bracketed dir exists, NO look-alike  -> tools say "does not exist"
#   B) look-alike 'v1.0b' also exists       -> tools act on the DECOY,
#      Remove-Item deletes it silently
#   E1) "test then create" collision: Test-Path -Path says False, New-Item says exists
#   E2) which common path cmdlets have -LiteralPath
#   E3) backtick-escaping brackets inside -Path matches nothing
# NOTE: New-Item has NO -LiteralPath parameter; creation goes through -Path,
#       which creates the literal name.
# Run in BOTH shells:
#   powershell -NoProfile -ExecutionPolicy Bypass -File probe-pswild.ps1 -Tag 51
#   pwsh        -NoProfile                      -File probe-pswild.ps1 -Tag 7
param([string]$Tag = "x")

$ErrorActionPreference = "Continue"
Write-Output ("shell: " + $PSVersionTable.PSVersion.ToString() + "  tag=" + $Tag)
Set-Location -LiteralPath $env:TEMP
$root = Join-Path $env:TEMP ("yan-wild-" + $Tag)
if (Test-Path -LiteralPath $root) { Remove-Item -LiteralPath $root -Recurse -Force }
$null = New-Item -ItemType Directory -Path $root

# ---------- scenario A: no look-alike ----------
Write-Output "===== scenario A: bracketed dir, no look-alike ====="
$realA = Join-Path $root "a-dir\v1.0[beta]"
$null = New-Item -ItemType Directory -Path $realA            # literal name created
$null = New-Item -ItemType File -Path (Join-Path $realA "inside.txt") -Value "real-A"
Write-Output ("created on disk: " + (Test-Path -LiteralPath $realA))

Write-Output ("A1 Test-Path -Path:       " + (Test-Path $realA))
Write-Output ("A1 Test-Path -LiteralPath:" + (Test-Path -LiteralPath $realA))
$a = @(Get-ChildItem -Path $realA -ErrorAction SilentlyContinue)
Write-Output ("A2 Get-ChildItem -Path: " + $a.Count + " item(s), no error")
$a2 = @(Get-ChildItem -LiteralPath $realA)
Write-Output ("A2 Get-ChildItem -LiteralPath: " + $a2.Count + " item(s): " + (($a2 | ForEach-Object Name) -join ","))
try {
    Set-Location -Path $realA -ErrorAction Stop
    Write-Output ("A3 Set-Location -Path: OK (unexpected)")
    Set-Location -LiteralPath $env:TEMP
} catch {
    Write-Output ("A3 Set-Location -Path ERROR: " + $_.Exception.Message)
}
try {
    $null = Get-Content -Path (Join-Path $realA "inside.txt") -ErrorAction Stop
    Write-Output "A4 Get-Content -Path: OK (unexpected)"
} catch {
    Write-Output ("A4 Get-Content -Path ERROR: " + $_.Exception.Message)
}
try {
    Remove-Item -Path $realA -Recurse -Force -ErrorAction Stop
    Write-Output "A5 Remove-Item -Path: no error"
} catch {
    Write-Output ("A5 Remove-Item -Path ERROR: " + $_.Exception.Message)
}
Write-Output ("A5 dir still there after Remove-Item -Path: " + (Test-Path -LiteralPath $realA))

# ---------- scenario B: look-alike exists ----------
Write-Output "===== scenario B: bracketed dir + look-alike 'v1.0b' ====="
$rootB = Join-Path $root "b-dir"
$realB = Join-Path $rootB "v1.0[beta]"
$decoy = Join-Path $rootB "v1.0b"
$null = New-Item -ItemType Directory -Path $realB
$null = New-Item -ItemType File -Path (Join-Path $realB "inside.txt") -Value "real-B"
$null = New-Item -ItemType Directory -Path $decoy
$null = New-Item -ItemType File -Path (Join-Path $decoy "decoy.txt") -Value "decoy"
Write-Output ("created: real=" + (Test-Path -LiteralPath $realB) + " decoy=" + (Test-Path -LiteralPath $decoy))

Write-Output ("B1 Test-Path 'v1.0[beta]': " + (Test-Path $realB) + "   <- matches the DECOY, not the real dir")
Write-Output ("B1 Test-Path 'v1.0[b]':    " + (Test-Path (Join-Path $rootB "v1.0[b]")) + "   <- [b] is a char class")
$b = @(Get-ChildItem -Path $realB -ErrorAction SilentlyContinue)
Write-Output ("B2 Get-ChildItem -Path real: " + $b.Count + " item(s): " + (($b | ForEach-Object Name) -join ",") + "   <- the DECOY's content")
$b2 = @(Get-ChildItem -LiteralPath $realB)
Write-Output ("B2 Get-ChildItem -LiteralPath real: " + $b2.Count + " item(s): " + (($b2 | ForEach-Object Name) -join ","))
try {
    Set-Location -Path $realB -ErrorAction Stop
    Write-Output ("B3 Set-Location -Path: now at " + (Get-Location).Path)
    Set-Location -LiteralPath $env:TEMP
} catch {
    Write-Output ("B3 Set-Location -Path ERROR: " + $_.Exception.Message)
}
Write-Output ("B4 before Remove-Item -Path: real=" + (Test-Path -LiteralPath $realB) + " decoy=" + (Test-Path -LiteralPath $decoy))
try {
    Remove-Item -Path $realB -Recurse -Force -ErrorAction Stop
    Write-Output "B4 Remove-Item -Path real: no error"
} catch {
    Write-Output ("B4 Remove-Item -Path real ERROR: " + $_.Exception.Message)
}
Write-Output ("B4 after: real=" + (Test-Path -LiteralPath $realB) + " decoy=" + (Test-Path -LiteralPath $decoy) + "   <- the DECOY died")

# ---------- E1: test-then-create collision ----------
Write-Output "===== E1: test-then-create collision ====="
$realC = Join-Path $root "c-dir\v1.0[beta]"
$null = New-Item -ItemType Directory -Path $realC
Write-Output ("E1 Test-Path -Path: " + (Test-Path $realC))
try {
    $null = New-Item -ItemType Directory -Path $realC -ErrorAction Stop
    Write-Output "E1 New-Item -Path: OK (unexpected)"
} catch {
    Write-Output ("E1 New-Item -Path ERROR: " + $_.Exception.Message)
}

# ---------- E2: -LiteralPath matrix ----------
Write-Output "===== E2: -LiteralPath matrix ====="
$names = "Test-Path","Get-Item","Get-ChildItem","Get-Content","Set-Content","Add-Content",
         "Set-Location","Push-Location","Get-Location","Remove-Item","Copy-Item","Move-Item",
         "Rename-Item","New-Item","New-ItemProperty","Get-ItemProperty","Set-ItemProperty",
         "Remove-ItemProperty","Resolve-Path","Split-Path","Join-Path","Clear-Content"
$yes = @(); $no = @()
foreach ($n in $names) {
    if ((Get-Command $n -ErrorAction SilentlyContinue).Parameters.ContainsKey("LiteralPath")) { $yes += $n } else { $no += $n }
}
Write-Output ("E2 with -LiteralPath (" + $yes.Count + "): " + ($yes -join ", "))
Write-Output ("E2 without (" + $no.Count + "): " + ($no -join ", "))

# ---------- E3: backtick escape does not work in -Path ----------
Write-Output "===== E3: backtick-escaped brackets in -Path ====="
$realD = Join-Path $root "d-dir\v1.0[beta]"
$null = New-Item -ItemType Directory -Path $realD
$null = New-Item -ItemType File -Path (Join-Path $realD "inside.txt") -Value "real-D"
$esc = $realD.Replace("[", "``[").Replace("]", "``]")
Write-Output ("E3 pattern: " + $esc)
$d = @(Get-ChildItem -Path $esc -ErrorAction SilentlyContinue)
Write-Output ("E3 Get-ChildItem -Path: " + $d.Count + " item(s)")
Write-Output ("E3 Test-Path -Path:     " + (Test-Path $esc))

# ---------- W: -WhatIf reveals the resolved target ----------
Write-Output "===== W: -WhatIf reveals the resolved target ====="
$null = New-Item -ItemType Directory -Path $decoy          # B4 deleted it; recreate
Write-Output "--- W1 Remove-Item -Path <real> -WhatIf:"
Remove-Item -Path $realB -Recurse -Force -WhatIf
Write-Output "--- W2 FullName string piped into Remove-Item -WhatIf:"
(Get-ChildItem -LiteralPath $realB).FullName | Remove-Item -Recurse -Force -WhatIf
Write-Output "--- W3 same string via ForEach-Object into -LiteralPath -WhatIf:"
(Get-ChildItem -LiteralPath $realB).FullName | ForEach-Object { Remove-Item -LiteralPath $_ -Recurse -Force -WhatIf }

# ---------- cleanup ----------
Set-Location -LiteralPath $env:TEMP
Remove-Item -LiteralPath $root -Recurse -Force
Write-Output ("cleanup: root exists=" + (Test-Path -LiteralPath $root))