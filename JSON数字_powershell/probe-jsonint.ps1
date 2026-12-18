# ConvertFrom-Json large-integer precision, Windows PowerShell 5.1 vs 7.
# ASCII only (5.1 reads BOM-less UTF-8 as GBK).
param([string]$Tag = 'x')
Write-Output ("TAG=" + $Tag + " PSVersion=" + $PSVersionTable.PSVersion.ToString())

$cases = @(
    '{"id": 1234567890123456789}',
    '{"n": 9007199254740993}',
    '{"n": 9007199254740991}',
    '{"n": 12345678901234567890}',
    '{"n": -9007199254740993}',
    '{"n": 9223372036854775807}',
    '{"n": 9223372036854775808}',
    '{"n": 1.5}',
    '{"n": 1e400}'
)
foreach ($json in $cases) {
    try {
        $o = $json | ConvertFrom-Json
        foreach ($prop in $o.PSObject.Properties) {
            $v = $prop.Value
            $t = if ($null -eq $v) { 'null' } else { $v.GetType().Name }
            $s = if ($v -is [double]) { $v.ToString('R', [System.Globalization.CultureInfo]::InvariantCulture) } else { [string]$v }
            Write-Output ("IN=" + $json + " | PROP=" + $prop.Name + " | OUT=" + $s + " | TYPE=" + $t)
        }
    } catch {
        Write-Output ("IN=" + $json + " | ERROR=" + $_.Exception.Message)
    }
}

# Round-trip through ConvertTo-Json
$rt = '{"id": 1234567890123456789}' | ConvertFrom-Json | ConvertTo-Json -Compress
Write-Output ("ROUNDTRIP=" + $rt)

# Same number via native pipeline (python) as reference: what is the exact decimal?
Write-Output ("REF-2pow53=" + [string]([math]::Pow(2,53)))
Write-Output ("REF-exact-2.675=" + ([double]2.675).ToString('R', [System.Globalization.CultureInfo]::InvariantCulture))