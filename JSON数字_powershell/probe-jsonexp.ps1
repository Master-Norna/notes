# ConvertFrom-Json: how the literal's shape picks the type (5.1 Decimal vs 7 Double). ASCII only.
param([string]$Tag = 'x')
Write-Output ("TAG=" + $Tag + " PSVersion=" + $PSVersionTable.PSVersion.ToString())
$cases = @(
    '{"a": 0.1}',
    '{"a": 1e-1}',
    '{"a": 0.10}',
    '{"a": -0.0}',
    '{"a": 100}',
    '{"a": 1.0}',
    '{"a": 3.0e2}'
)
foreach ($j in $cases) {
    $o = $j | ConvertFrom-Json
    $v = $o.a
    $t = $v.GetType().Name
    $s = if ($v -is [double]) { $v.ToString('R', [System.Globalization.CultureInfo]::InvariantCulture) } else { $v.ToString([System.Globalization.CultureInfo]::InvariantCulture) }
    Write-Output ("IN=" + $j + " TYPE=" + $t + " VAL=[" + $s + "]")
}