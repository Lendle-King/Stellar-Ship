#Requires -Version 5.1
param([Parameter(Mandatory)][string]$Directory)
$ErrorActionPreference = 'Stop'
$labels = @('Warmup','Walk','Entry','Chair','Terminal','Pan','Vista')
function Get-Percentile($Samples, [double]$P) {
    $values = @($Samples | Where-Object { $_ -gt 0 } | Sort-Object)
    if ($values.Count -lt 100) { return 'N/A' }
    return [Math]::Round($values[[int][Math]::Ceiling($P*$values.Count)-1],3)
}
$size = ''
$rows = foreach ($name in @('Base','Optimized','Live')) {
    $file = Join-Path $Directory "$name.csv"
    if (!(Test-Path $file)) { continue }
    # Ignore repeated CSV headers and trailing UE metadata.
    $data = @(Import-Csv -LiteralPath $file | Where-Object { $_.'Kestrel/Phase' -match '^[1-6](\.0+)?$' })
    if (!$data.Count) { throw "No Kestrel/Phase column in $file, check the raw CSV and trace." }
    $gpu = @('GPUTime','GPU Frame Time','GPU/Frame','GPU/FrameTime','GPU0/Frame') |
        Where-Object { $_ -in $data[0].PSObject.Properties.Name } | Select-Object -First 1
    if (!$gpu) { Write-Warning "No total GPU column for $name. Use the GPU track of the utrace." }
    foreach ($i in 1..6) {
        $set = @($data | Where-Object { [double]$_.'Kestrel/Phase' -eq $i -and
            ([int]$_.'Kestrel/FrameIndex' - 300) % 360 -ge 90 })
        if ($set.Count -lt 250) { throw "Incomplete phase $i in $file" }
        foreach ($row in $set) {
            $actual = "$($row.'Kestrel/Width')x$($row.'Kestrel/Height')"
            if (!$size) { $size = $actual }
            if ([double]$row.'Kestrel/Width' -lt 1 -or [double]$row.'Kestrel/Height' -lt 1) {
                throw "Missing viewport dimensions in $file."
            }
            if ($size -ne $actual -or [double]$row.'Kestrel/Limit' -ne 60 -or [double]$row.'Kestrel/ScalePct' -ne 100) {
                throw "Resolution, cap or foreground changed in $file. Repeat without switching windows."
            }
        }
        $times = @($set | ForEach-Object { [double]$_.FrameTime })
        $gpuTimes = @($set | ForEach-Object { if ($gpu) { [double]$_.$gpu } })
        [pscustomobject]@{
            Run=$name; View=$labels[$i]; Size=$size; N=$set.Count
            FrameP95ms=Get-Percentile $times .95
            GPUP50ms=Get-Percentile $gpuTimes .5
            GPUP95ms=Get-Percentile $gpuTimes .95
            CachePct=[math]::Round(100*($set | Measure-Object -Property 'Kestrel/Reuse' -Average).Average)
            VistaPct=[math]::Round(100*($set | Measure-Object -Property 'Kestrel/Vista' -Average).Average)
        }
    }
}
$rows | Export-Csv -NoTypeInformation -Encoding UTF8 -LiteralPath (Join-Path $Directory 'Summary.csv')
$rows | Format-Table -AutoSize
