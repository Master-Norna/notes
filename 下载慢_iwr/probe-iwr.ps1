# Invoke-WebRequest progress-bar slowdown probe. ASCII only.
#
# Downloads the same file from a local server three ways and times each
# (wall clock and this process's CPU time):
#   1. Invoke-WebRequest with the default progress rendering
#   2. Invoke-WebRequest with $ProgressPreference = 'SilentlyContinue'
#   3. [Net.WebClient]::DownloadFile
# Then compares the SHA256 of the copies (pure .NET, no module autoloading)
# and removes its scratch dir.
#
# One-time setup (in another window; serves 30 MB big.bin and 60 MB big60.bin):
#   python -c "import os; d=os.path.join(os.environ['TEMP'],'yan-big-20261214'); os.makedirs(d,exist_ok=True); open(os.path.join(d,'big.bin'),'wb').write(b'\0'*30000000); open(os.path.join(d,'big60.bin'),'wb').write(b'\0'*60000000)"
#   python -m http.server 8791 --bind 127.0.0.1 --directory "$env:TEMP\yan-big-20261214"
#
# Usage:
#   powershell -NoProfile -ExecutionPolicy Bypass -File probe-iwr.ps1 -Tag 51
#   pwsh -NoProfile -File probe-iwr.ps1 -Tag 7
#   pwsh -NoProfile -File probe-iwr.ps1 -Tag 51-60mb -Url http://127.0.0.1:8791/big60.bin
param([string]$Tag = 'x', [string]$Url = 'http://127.0.0.1:8791/big.bin')

function Measure-WithCpu([scriptblock]$Block) {
    $cpu0 = (Get-Process -Id $PID).TotalProcessorTime
    $wall = Measure-Command $Block
    $cpu1 = (Get-Process -Id $PID).TotalProcessorTime
    '{0:N1} s wall, {1:N1} s cpu' -f $wall.TotalSeconds, ($cpu1 - $cpu0).TotalSeconds
}

function Get-Sha256([string]$Path) {
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try {
        $stream = [System.IO.File]::OpenRead($Path)
        try {
            return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-', '')
        } finally { $stream.Dispose() }
    } finally { $sha.Dispose() }
}

Write-Output ("Shell: " + $PSVersionTable.PSVersion.ToString() + " (" + $PSVersionTable.PSEdition + ")")
Write-Output ("ProgressPreference(default): " + $ProgressPreference)
Write-Output ("Url: " + $Url)
$dir = Join-Path $env:TEMP ('yan-iwr-' + $Tag)
New-Item -ItemType Directory -Path $dir -Force | Out-Null
$o1 = Join-Path $dir 'a.bin'
Write-Output ("IWR default progress: " + (Measure-WithCpu { Invoke-WebRequest -Uri $Url -OutFile $o1 }))
$ProgressPreference = 'SilentlyContinue'
$o2 = Join-Path $dir 'b.bin'
Write-Output ("IWR Silent: " + (Measure-WithCpu { Invoke-WebRequest -Uri $Url -OutFile $o2 }))
try {
    $o3 = Join-Path $dir 'c.bin'
    $wc = New-Object Net.WebClient
    Write-Output ("WebClient.DownloadFile: " + (Measure-WithCpu { $wc.DownloadFile($Url, $o3) }))
    $files = @($o1, $o2, $o3)
} catch {
    Write-Output ("WebClient: unavailable here -> " + $_.Exception.Message)
    $files = @($o1, $o2)
}
$h = @()
foreach ($f in $files) { $h += (Get-Sha256 $f) }
Write-Output ("sizes: " + (($files | ForEach-Object { (Get-Item -LiteralPath $_).Length }) -join ', '))
Write-Output ("all hashes equal: " + (($h | Select-Object -Unique).Count -eq 1))
Remove-Item -LiteralPath $dir -Recurse -Force
