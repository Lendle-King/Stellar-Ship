#Requires -Version 5.1
[CmdletBinding()]
param(
    [string]$EngineRoot = $env:UE_ROOT,
    [ValidateRange(960,7680)][int]$Width = 1920,
    [ValidateRange(540,4320)][int]$Height = 1080,
    [switch]$IncludeLive,
    [switch]$BeforeMaterials,
    [switch]$BeforeSurfaces,
    [switch]$BeforeOptics,
    [switch]$StaticControl,
    [switch]$Reverse
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if (!$EngineRoot) { $EngineRoot = Join-Path $env:ProgramFiles 'Epic Games/UE_5.6' }
$EngineRoot = (Resolve-Path -LiteralPath $EngineRoot).Path
$editor = Join-Path $EngineRoot 'Engine/Binaries/Win64/UnrealEditor.exe'
$base = '4be7c7f7fe4c3b787d7838b1d78b57fa19b77710'
$root = Join-Path $PSScriptRoot 'Saved/Compare'
if (([int]$BeforeMaterials.IsPresent + [int]$BeforeSurfaces.IsPresent + [int]$BeforeOptics.IsPresent + [int]$StaticControl.IsPresent) -gt 1) { throw "Select only one baseline" }
if ($StaticControl) {
    $base = 'same scene with -StaticMetal'
    $root = Join-Path $root 'StaticControl'
} elseif ($BeforeOptics) {
    $base = '95e1795096d6c2e8ec002babb864f1e3d5315bd1'
    $root = Join-Path $root 'Optics'
} elseif ($BeforeSurfaces) {
    $base = 'e037beb0d44a8b593943b72405eed0b83f611ce4'
    $root = Join-Path $root 'Surfaces'
} elseif ($BeforeMaterials) {
    $base = '0141a99a7a04fe24cedb1e0175714303e3c447d7'
    $root = Join-Path $root 'Materials'
}
Write-Host "Benchmark baseline $base"
$results = Join-Path $root (Get-Date -Format 'yyyyMMdd-HHmmss')
[void][IO.Directory]::CreateDirectory($results)
$old = Join-Path $root 'Base/UE5'
$version = Join-Path $old 'benchmark-base.txt'
$tag = $base + '-' + (Get-FileHash -LiteralPath $PSCommandPath).Hash +
    (Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'Source/StellarShip/Measure.inl')).Hash +
    (Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'Source/StellarShip/Route.h')).Hash

function Install-KestrelBaseline {
    if ((Test-Path $version) -and (Get-Content $version -Raw).Trim() -eq $tag) { return }
    $repo = Split-Path $PSScriptRoot -Parent
    git -C $repo rev-parse --verify --quiet "$base^{commit}" | Out-Null
    if ($LASTEXITCODE -ne 0) {
        git -C $repo fetch --depth=1 origin $base
        if ($LASTEXITCODE -ne 0) { throw "Need baseline $base. Check git remote origin." }
    }
    $zip = Join-Path $root 'UE5.zip'
    git -C $repo archive --format=zip "--output=$zip" $base UE5
    if ($LASTEXITCODE -ne 0) { throw 'git archive failed' }
    Expand-Archive -LiteralPath $zip -DestinationPath (Join-Path $root 'Base') -Force
    if ($BeforeMaterials -or $BeforeSurfaces -or $BeforeOptics) {
        # Same native route and timing driver already present in this revision.
        Set-Content -LiteralPath $version -Value $tag -Encoding ASCII
        return
    }
    $src = Join-Path $old 'Source/StellarShip'
    foreach ($file in @('Measure.inl','Route.h')) {
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot "Source/StellarShip/$file") -Destination $src -Force
    }
    $cpp = Join-Path $src 'Habitat.cpp'
    $code = [IO.File]::ReadAllText($cpp)
    $headers = @'
#include "Route.h"
#include "ProfilingDebugging/CsvProfiler.h"
#if CSV_PROFILER
CSV_DEFINE_CATEGORY(Kestrel, true);
#endif
'@
    $patch = @'
    static int32 BenchFrame = 0;
    constexpr bool bBenchmark = true;
    constexpr bool bLastReuse = false;
    constexpr bool bVista = false;
#include "Measure.inl"
'@
    # Only the extracted benchmark copy gets the driver. Equalize cap and
    # prevent save access. Original world, assets, Canvas and shaders remain.
    $code = $code.Replace('IMPLEMENT_PRIMARY_GAME_MODULE', $headers + "`nIMPLEMENT_PRIMARY_GAME_MODULE")
    $code = $code.Replace('    const Kestrel::Pose Target', $patch + "`n    const Kestrel::Pose Target")
    $code = $code.Replace('!bSmoke && UGameplayStatics::DoesSaveGameExist(Slot, 0)', '!bSmoke && !FParse::Param(FCommandLine::Get(), TEXT("KestrelBench")) && UGameplayStatics::DoesSaveGameExist(Slot, 0)')
    $code = $code.Replace('if (!bSmoke)', 'if (!FParse::Param(FCommandLine::Get(), TEXT("KestrelBench")) && !bSmoke)')
    $code = $code.Replace('Super::SetupPlayerInputComponent(Input);', 'Super::SetupPlayerInputComponent(Input); if (FParse::Param(FCommandLine::Get(), TEXT("KestrelBench"))) return;')
    $code = $code.Replace('Pacing.Step(Quality, DeltaSeconds, bForeground, bMoving, bTerminal)', 'bForeground ? 60 : 8')
    if (!$code.Contains('#include "Measure.inl"') -or !$code.Contains('bForeground ? 60 : 8')) { throw 'Baseline patch failed' }
    [IO.File]::WriteAllText($cpp,$code)
    Set-Content -LiteralPath $version -Value $tag -Encoding ASCII
}

function Invoke-KestrelRun([string]$Name) {
    $dir = $PSScriptRoot
    $map = 'Optimized'
    $more = ''
    if ($Name -eq 'Base' -and !$StaticControl) {
        $dir = $old
        if (!$BeforeMaterials -and !$BeforeSurfaces -and !$BeforeOptics) { $map = 'Generated' }
    }
    if ($Name -eq 'Live') { $more = ' -KestrelNoCache -KestrelNoVista' }
    $project = Join-Path $dir 'StellarShip.uproject'
    $trace = Join-Path $results "$Name.utrace"
    $csv = Join-Path $dir 'Saved/Profiling/CSV'
    $start = (Get-Date).AddSeconds(-1)
    $line = '"' + $project + '" /Game/' + $map + '/Habitat -game -windowed -ForceRes' +
        " -ResX=$Width -ResY=$Height -NoVSync -nosplash -nosound -nop4 -KestrelBench" +
        ' -KestrelProfile=Native -KestrelMaxFPS=60 -csvGpuStats -trace=cpu,gpu,frame,bookmark -tracefile="' +
        $trace + '"' + $more
    Write-Host "Running $Name. Keep game in foreground and do not resize."
    $process = Start-Process -FilePath $editor -ArgumentList $line -PassThru
    if (!$process.WaitForExit(900000)) { throw "Timed out PID $($process.Id)" }
    if ($process.ExitCode -ne 0) { throw "$Name failed. See $dir/Saved/Logs" }
    $file = Get-ChildItem -LiteralPath $csv -Filter '*.csv' | Where-Object { $_.LastWriteTime -ge $start } |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (!$file) { throw "No new CSV found for $Name. See $dir/Saved/Logs and $trace" }
    Copy-Item -LiteralPath $file.FullName -Destination (Join-Path $results "$Name.csv")
}

if (!$StaticControl) { Install-KestrelBaseline }
Set-Content -LiteralPath (Join-Path $results 'baseline.txt') -Value $base -Encoding ASCII
$prepare = Join-Path $PSScriptRoot 'Deploy.ps1'
if (!$StaticControl) {
    & (Join-Path $old 'Deploy.ps1') Prepare -EngineRoot $EngineRoot
    & $prepare Prepare -EngineRoot $EngineRoot
}
$runs = @('Base','Optimized')
if ($IncludeLive) { $runs += 'Live' }
if ($Reverse) { [array]::Reverse($runs) }
Write-Host "Results: $results"
$usingStatic = $false
try {
    foreach ($run in $runs) {
        if ($StaticControl) {
            $usingStatic = $run -eq 'Base'
            & $prepare Prepare -EngineRoot $EngineRoot -StaticMetal:$usingStatic
        }
        Invoke-KestrelRun $run
    }
} finally {
    if ($usingStatic) { & $prepare Prepare -EngineRoot $EngineRoot }
}
& (Join-Path $PSScriptRoot 'Tools/Summarize.ps1') -Directory $results
