# probe-jsondepth.ps1 -- ConvertTo-Json default-depth probe. ASCII only.
# Default -Depth 2 replaces deeper objects with their string form;
# scalars don't consume depth; nested arrays do; the root does not.
# 5.1 is silent; 7.1+ warns ("truncated", though it stringifies).
# Run in BOTH shells:
#   powershell -NoProfile -ExecutionPolicy Bypass -File probe-jsondepth.ps1
#   pwsh        -NoProfile                      -File probe-jsondepth.ps1
Write-Output ("shell: " + $PSVersionTable.PSVersion.ToString())

$obj = [pscustomobject]@{
    a = [pscustomobject]@{
        b = [pscustomobject]@{
            c = [pscustomobject]@{ d = 1 }
        }
    }
}

Write-Output "--- default depth:"
$json = $obj | ConvertTo-Json
Write-Output $json
Write-Output ("contains d? " + ($json -match '"d"'))

Write-Output "--- -Depth 3:"
Write-Output ($obj | ConvertTo-Json -Depth 3)

Write-Output "--- -Depth 10:"
$json2 = $obj | ConvertTo-Json -Depth 10
Write-Output $json2

Write-Output "--- -Depth 0:"
try {
    $json3 = $obj | ConvertTo-Json -Depth 0
    Write-Output $json3
} catch {
    Write-Output ("ERROR: " + $_.Exception.Message)
}

Write-Output "--- -Depth 1000:"
try { Write-Output ($obj | ConvertTo-Json -Depth 1000) }
catch { Write-Output ("ERROR: " + $_.Exception.Message) }

Write-Output "--- roundtrip of -Depth 10 output:"
$back = $json2 | ConvertFrom-Json
Write-Output ("back.a.b.c.d = " + $back.a.b.c.d)

# hashtables: scalars don't consume depth
$h = @{ a = @{ b = @{ c = 1 } } }
Write-Output "--- hashtable, default depth (scalars are free):"
Write-Output ($h | ConvertTo-Json)

# hashtable cutoff string is the type name
$h2 = @{ a = @{ b = @{ c = @{ d = 1 } } } }
Write-Output "--- hashtable 4 objects deep, default depth:"
Write-Output ($h2 | ConvertTo-Json)

# string interpolation forms of the two object kinds
$ps = [pscustomobject]@{ d = 1 }
$ht = @{ d = 1 }
Write-Output ("interp pscustomobject: $ps")
Write-Output ("interp hashtable:      $ht")

# arrays: a nested array consumes one level
$h3 = @{ a = @( @{ b = @{ c = @{ d = 1 } } } ) }
Write-Output "--- array inside hashtable, default depth:"
Write-Output ($h3 | ConvertTo-Json)
Write-Output "--- array inside hashtable, -Depth 5:"
Write-Output ($h3 | ConvertTo-Json -Depth 5)

# top-level array via -InputObject (the pipeline would unroll it)
$arr = @( [pscustomobject]@{ x = [pscustomobject]@{ y = [pscustomobject]@{ z = 1 } } } )
Write-Output "--- -InputObject top-level array, default depth:"
Write-Output (ConvertTo-Json -InputObject $arr)
Write-Output "--- -InputObject top-level array, -Depth 5:"
Write-Output (ConvertTo-Json -InputObject $arr -Depth 5)

# pipeline form of the same array (unrolled by the pipeline)
Write-Output "--- top-level array via pipeline, default depth:"
Write-Output ($arr | ConvertTo-Json)

# ConvertFrom-Json side: arrays survive
Write-Output "--- ConvertFrom-Json single-element array:"
$rt = '{"items":[{"id":1}]}' | ConvertFrom-Json
Write-Output ("items is array? " + ($rt.items -is [array]) + "  count=" + @($rt.items).Count)
Write-Output "--- ConvertFrom-Json empty array:"
$rt2 = '{"items":[]}' | ConvertFrom-Json
Write-Output ("items is array? " + ($rt2.items -is [array]) + "  null? " + ($null -eq $rt2.items))