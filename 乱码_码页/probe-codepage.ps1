# probe-codepage.ps1 -- evidence probe for the code-page mojibake article
# (the Chinese-edition article markdown in this directory). ASCII only:
# 0 non-ASCII bytes, verified.
#
# Measures how PowerShell decodes native-command stdout, i.e. the value of
# [Console]::OutputEncoding, in five situations:
#   base   : defaults of a real console (console CP 936 / gb2312 / UTF-8 bytes
#            captured as mojibake, GBK bytes captured correctly)
#   chcp   : run "chcp 65001" first, then re-read the console CP and the .NET
#            value, then capture again (console CP moves, .NET value stays)
#   setenc : set [Console]::OutputEncoding = UTF8 first, then capture UTF-8 and
#            GBK bytes; also reports whether chcp itself moved
#   cp     : snapshots of GetConsoleCP / GetConsoleOutputCP / OutputEncoding at
#            start, after "chcp 65001", after "chcp 936" (restore), and after
#            the setter (needs a real console; Add-Type P/Invoke, ASCII source)
#   git    : temp repo, one commit with a Chinese message, capture
#            "git log --oneline" before and after the setter (repo deleted)
#   reader : runs the article's own repro snippet verbatim ($x = python -c ...
#            plus the codepoint expansion), echoing each command line, so the
#            printed commands stay tested
#
# The mojibake only reproduces inside a REAL console. From an existing
# terminal (which IS a real console) run the probe directly:
#   powershell -NoProfile -ExecutionPolicy Bypass -File probe-codepage.ps1 -Mode base -Tag me
#   Get-Content (Join-Path $env:TEMP 'yan-cpg-me.txt')
# From a redirected session (CI, pipes) Start-Process builds a real console:
#   Start-Process powershell -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','E:\...\probe-codepage.ps1','-Mode','base','-Tag','51-base' -WindowStyle Hidden -Wait
# Use pwsh instead of powershell for PowerShell 7. Running the same file with
# plain redirection (no Start-Process) shows the redirected-session contrast:
# [Console]::OutputEncoding is utf-8 there and nothing breaks.
# Results are written to %TEMP%\yan-cpg-<Tag>.txt.
param([string]$Mode = 'base', [string]$Tag = 'x')

$out = Join-Path $env:TEMP ("yan-cpg-" + $Tag + ".txt")
$lines = @()
$lines += "Mode: " + $Mode
$lines += "Shell: " + $PSVersionTable.PSVersion.ToString()

$utf8hex = 'e4b8ade69687e8be93e587bae6b58be8af95'   # six CJK chars in UTF-8
$gbkhex  = 'd6d0cec4'                          # two CJK chars in GBK
$utf8Expected = -join ([char]0x4E2D, [char]0x6587, [char]0x8F93, [char]0x51FA, [char]0x6D4B, [char]0x8BD5)
$gbkExpected  = -join ([char]0x4E2D, [char]0x6587)

function Capture-Bytes([string]$hex) {
    $code = "import sys;sys.stdout.buffer.write(bytes.fromhex('" + $hex + "'))"
    return [string](& python -c $code)
}
function Format-Codepoints([string]$s) {
    return (([int[]][char[]]$s | ForEach-Object { 'U+{0:X4}' -f $_ }) -join ' ')
}
function Report([string]$label, [string]$raw, [string]$expected) {
    $script:lines += ($label + " codepoints: " + (Format-Codepoints $raw))
    $script:lines += ($label + " equals expected: " + ($raw -eq $expected))
}

switch ($Mode) {
    'base' {
        $lines += "Console.OutputEncoding: " + [Console]::OutputEncoding.WebName
        $lines += "chcp: " + ((cmd /c chcp) -join ' ')
        Report 'utf8-bytes' (Capture-Bytes $utf8hex) $utf8Expected
        Report 'gbk-bytes'  (Capture-Bytes $gbkhex)  $gbkExpected
    }
    'chcp' {
        $lines += "chcp before: " + ((cmd /c chcp) -join ' ')
        $null = chcp.com 65001
        $lines += "chcp after: " + ((cmd /c chcp) -join ' ')
        $lines += "Console.OutputEncoding after chcp: " + [Console]::OutputEncoding.WebName
        Report 'utf8-bytes-after-chcp' (Capture-Bytes $utf8hex) $utf8Expected
    }
    'setenc' {
        [Console]::OutputEncoding = [Text.Encoding]::UTF8
        $lines += "Console.OutputEncoding after setter: " + [Console]::OutputEncoding.WebName
        $lines += "chcp after setter: " + ((cmd /c chcp) -join ' ')
        Report 'utf8-bytes-after-setter' (Capture-Bytes $utf8hex) $utf8Expected
        Report 'gbk-bytes-after-setter'  (Capture-Bytes $gbkhex)  $gbkExpected
    }
    'cp' {
        $src = '[DllImport("kernel32.dll")] public static extern uint GetConsoleCP(); [DllImport("kernel32.dll")] public static extern uint GetConsoleOutputCP();'
        Add-Type -Name K32 -Namespace W -MemberDefinition $src
        function Snap([string]$label) {
            $script:lines += ($label + " chcp-cmd: " + ((cmd /c chcp) -join ' '))
            $script:lines += ($label + " GetConsoleCP: " + [W.K32]::GetConsoleCP() + " GetConsoleOutputCP: " + [W.K32]::GetConsoleOutputCP() + " OutputEncoding: " + [Console]::OutputEncoding.WebName)
        }
        Snap 'start'
        $null = chcp.com 65001
        Snap 'after-chcp-65001'
        $null = chcp.com 936
        Snap 'after-chcp-936'
        [Console]::OutputEncoding = [Text.Encoding]::UTF8
        Snap 'after-setter'
    }
    'git' {
        $repo = Join-Path $env:TEMP ("yan-cpgit-" + $Tag)
        if (Test-Path -LiteralPath $repo) { Remove-Item -Recurse -Force -LiteralPath $repo }
        New-Item -ItemType Directory -Path $repo | Out-Null
        $null = git -C $repo init -q 2>&1
        Set-Content -LiteralPath (Join-Path $repo 'a.txt') -Value 'hello' -Encoding ASCII
        $null = git -C $repo add a.txt 2>&1
        $msg = -join ([char]0x4E2D, [char]0x6587, [char]0x63D0, [char]0x4EA4)
        $null = git -C $repo -c user.name=yan -c user.email=yan@example.com commit -q -m $msg 2>&1
        $raw = [string](git -C $repo log --oneline)
        $after = $raw.Substring($raw.IndexOf(' ') + 1)
        $lines += "git message part codepoints (before fix): " + (Format-Codepoints $after)
        $lines += "git message part equals (before fix): " + ($after -eq $msg)
        [Console]::OutputEncoding = [Text.Encoding]::UTF8
        $raw2 = [string](git -C $repo log --oneline)
        $after2 = $raw2.Substring($raw2.IndexOf(' ') + 1)
        $lines += "git message part codepoints (after setter): " + (Format-Codepoints $after2)
        $lines += "git message part equals (after setter): " + ($after2 -eq $msg)
        Remove-Item -Recurse -Force -LiteralPath $repo
    }
    'reader' {
        $cmd1 = '$x = python -c "import sys;sys.stdout.buffer.write(bytes.fromhex(''' + $utf8hex + '''))"'
        $cmd2 = "([int[]][char[]]`$x | ForEach-Object { 'U+{0:X4}' -f `$_ }) -join ' '"
        $lines += "WebName: " + [Console]::OutputEncoding.WebName
        $lines += "cmd: " + $cmd1
        $null = Invoke-Expression $cmd1
        $lines += "cmd: " + $cmd2
        $lines += "codepoints: " + (Invoke-Expression $cmd2)
    }
}
$lines | Set-Content -LiteralPath $out -Encoding UTF8