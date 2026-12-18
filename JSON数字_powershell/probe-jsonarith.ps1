# ConvertFrom-Json number behavior: 5.1 Decimal vs 7 Double. ASCII only.
param([string]$Tag = 'x')
Write-Output ("TAG=" + $Tag + " PSVersion=" + $PSVersionTable.PSVersion.ToString())

function Fmt($v) {
    if ($null -eq $v) { return 'null' }
    if ($v -is [double]) { return $v.ToString('R', [System.Globalization.CultureInfo]::InvariantCulture) }
    if ($v -is [decimal]) { return $v.ToString([System.Globalization.CultureInfo]::InvariantCulture) }
    return [string]$v
}

# T1: exact decimal arithmetic vs binary float
$o = '{"a": 0.1, "b": 0.2}' | ConvertFrom-Json
Write-Output ("T1 a-type=" + $o.a.GetType().Name + " sum=" + (Fmt ($o.a + $o.b)) + " sum-eq-0.3=" + (($o.a + $o.b) -eq 0.3))

# T2: money
$p = '{"price": 19.99, "qty": 3}' | ConvertFrom-Json
Write-Output ("T2 price-type=" + $p.price.GetType().Name + " total=" + (Fmt ($p.price * $p.qty)))

# T3: trailing zeros / scale + round-trip
$x = '{"x": 1.10}' | ConvertFrom-Json
Write-Output ("T3 x-type=" + $x.x.GetType().Name + " val=[" + (Fmt $x.x) + "] roundtrip=" + ($x | ConvertTo-Json -Compress))

# T4: exponent notation
$e = '{"n": 1e2}' | ConvertFrom-Json
Write-Output ("T4 n-type=" + $e.n.GetType().Name + " val=" + (Fmt $e.n))

# T5: beyond Int64 and beyond Decimal range
$b1 = '{"n": 99999999999999999999999999999}'
$b2 = '{"n": 999999999999999999999999999999}'
foreach ($j in @($b1, $b2)) {
    try {
        $r = $j | ConvertFrom-Json
        Write-Output ("T5 in=" + $j + " type=" + $r.n.GetType().Name + " val=" + (Fmt $r.n))
    } catch {
        Write-Output ("T5 in=" + $j + " ERROR=" + $_.Exception.Message)
    }
}

# T6: Infinity handling + serialize back
try {
    $inf = '{"n": 1e400}' | ConvertFrom-Json
    Write-Output ("T6 type=" + $inf.n.GetType().Name + " val=" + (Fmt $inf.n) + " tojson=" + ($inf | ConvertTo-Json -Compress))
} catch {
    Write-Output ("T6 ERROR=" + $_.Exception.Message)
}

# T7: 29 significant digits of a float
$f = '{"x": 0.12345678901234567890123456789}' | ConvertFrom-Json
Write-Output ("T7 x-type=" + $f.x.GetType().Name + " val=" + (Fmt $f.x))

# T8: -is [double] type check
Write-Output ("T8 is-double=" + ($o.a -is [double]) + " is-decimal=" + ($o.a -is [decimal]))