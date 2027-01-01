#Requires -Version 5.1
[CmdletBinding()]
param(
    [Parameter(Position=0)]
    [ValidateSet('Check','Prepare','Play','Editor','Test','Package')]
    [string]$Action = 'Play',
    [string]$EngineRoot = $env:UE_ROOT,
    [string]$Archive = (Join-Path $PSScriptRoot 'Out'),
    [switch]$Reimport,
    [switch]$StaticMetal,
    [Alias('Profile')]
    [ValidateSet('Balanced','Eco','Native')]
    [string]$DisplayProfile = 'Native',
    [ValidateRange(15,60)]
    [int]$MaxFPS = 60,
    [switch]$Windowed,
    [switch]$Stats,
    [switch]$NoCache,
    [switch]$NoVista
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$Project = Join-Path $PSScriptRoot 'StellarShip.uproject'
$Map = '/Game/Optimized/Habitat'
$Assembly = Join-Path $PSScriptRoot 'Tools/assemble.py'
$Manifest = Join-Path $PSScriptRoot 'Payload/checksums.json'
$Optimized = Join-Path $PSScriptRoot 'Optimized/checksums.json'
$Saved = Join-Path $PSScriptRoot 'Saved'
$Ready = Join-Path $Saved 'Kestrel.ready'
$Stamp = Join-Path $Saved 'Kestrel.stamp'
$World = Join-Path $PSScriptRoot 'Content/Optimized/Habitat.umap'

function Confirm-KestrelFiles {
    $files = Get-Content -LiteralPath $Manifest -Raw | ConvertFrom-Json
    $count = 0
    foreach ($entry in $files.PSObject.Properties) {
        $file = Join-Path $PSScriptRoot ('Payload/' + $entry.Name)
        if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $entry.Value) {
            throw "Payload mismatch: $file. Restore it from ue5-optimized or rerun the export verification."
        }
        $count++
    }
    if ($count -ne 22) { throw "Expected 11 FBX, 10 PNG and one layout. Found $count." }
    $second = Get-Content -LiteralPath $Optimized -Raw | ConvertFrom-Json
    foreach ($entry in $second.PSObject.Properties) {
        $file = Join-Path $PSScriptRoot ('Optimized/' + $entry.Name)
        if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $entry.Value) {
            throw "Optimized asset mismatch: $file"
        }
        $count++
    }
    if ($count -ne 88) { throw "Incomplete optimized manifest ($count files)" }
    Write-Host "Verified all $count input files."
}

function Invoke-KestrelTool([string]$Tool, [string[]]$Arguments) {
    & $Tool @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Tool failed with code $LASTEXITCODE" }
}

Confirm-KestrelFiles
if ($Action -eq 'Check') { return }
if (!$EngineRoot) { $EngineRoot = Join-Path $env:ProgramFiles 'Epic Games/UE_5.6' }
$EngineRoot = (Resolve-Path -LiteralPath $EngineRoot).Path
$Batch = Join-Path $EngineRoot 'Engine/Build/BatchFiles'
$Build = Join-Path $Batch 'Build.bat'
$Uat = Join-Path $Batch 'RunUAT.bat'
$Editor = Join-Path $EngineRoot 'Engine/Binaries/Win64/UnrealEditor.exe'
$Command = Join-Path $EngineRoot 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
foreach ($tool in @($Editor,$Command,$Build,$Uat)) {
    if (!(Test-Path -LiteralPath $tool)) { throw "Missing $tool. Set -EngineRoot to the UE_5.6 installation." }
}
$Version = Get-Content -LiteralPath (Join-Path $EngineRoot 'Engine/Build/Build.version') -Raw | ConvertFrom-Json
if ($Version.MajorVersion -ne 5 -or $Version.MinorVersion -ne 6) { throw 'Use UE 5.6.x to match this project.' }
[void][IO.Directory]::CreateDirectory($Saved)
[void][IO.Directory]::CreateDirectory((Join-Path $PSScriptRoot 'Content'))
Write-Host "Building StellarShipEditor against $EngineRoot"
Invoke-KestrelTool $Build @('StellarShipEditor','Win64','Development',"-Project=$Project",'-WaitMutex','-NoHotReloadFromIDE')
$fingerprint = ((Get-FileHash -LiteralPath $Assembly).Hash + (Get-FileHash -LiteralPath $Manifest).Hash + (Get-FileHash -LiteralPath $Optimized).Hash + [string][int]$StaticMetal.IsPresent)
if ($Reimport -or !(Test-Path $World) -or !(Test-Path $Stamp) -or (Get-Content $Stamp -Raw).Trim() -ne $fingerprint) {
    if (Test-Path $Ready) { Remove-Item -LiteralPath $Ready }
    if (Test-Path $Stamp) { Remove-Item -LiteralPath $Stamp }
    Write-Host 'Generating native static meshes, materials and the Habitat map. First launch can take several minutes.'
    $savedMetal = $env:KESTREL_STATIC_METAL
    try {
        $env:KESTREL_STATIC_METAL = [string][int]$StaticMetal.IsPresent
        Invoke-KestrelTool $Command @($Project,'/Engine/Maps/Entry',"-ExecutePythonScript=$Assembly",'-unattended','-nop4','-nosplash','-nosound','-stdout','-FullStdOutLogOutput')
    } finally {
        $env:KESTREL_STATIC_METAL = $savedMetal
    }
    if (!(Test-Path $Ready) -or !(Test-Path $World)) {
        throw "Import did not finish. See $Saved/Logs/StellarShip.log for the Python traceback."
    }
    Set-Content -Path $Stamp -Value $fingerprint -Encoding ASCII
}
if ($Action -eq 'Prepare') { Write-Host "Ready: $World"; return }
if ($Action -in @('Test','Package')) {
    $report = Join-Path $Saved 'Kestrel.smoke'
    if (Test-Path $report) { Remove-Item -LiteralPath $report }
    $argLine = '"' + $Project + '" ' + $Map + ' -game -KestrelSmoke -unattended -nosound -nop4 -windowed -ResX=960 -ResY=540'
    $probe = Start-Process -FilePath $Command -ArgumentList $argLine -PassThru
    if (!$probe.WaitForExit(900000)) { throw "Smoke test timed out (PID $($probe.Id)). Check Saved/Logs." }
    if ($probe.ExitCode -ne 0 -or !(Test-Path $report) -or (Get-Content -LiteralPath $report -Raw).Trim() -ne 'KESTREL_RUNTIME_PASS') {
        throw 'Runtime self-test failed. Check the map, screen material and Saved/Logs/StellarShip.log.'
    }
    Write-Host 'KESTREL_RUNTIME_PASS'
    if ($Action -eq 'Test') { return }
}
if ($Action -eq 'Package') {
    $Archive = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Archive)
    Invoke-KestrelTool $Uat @('BuildCookRun',"-project=$Project",'-noP4','-unattended','-platform=Win64','-clientconfig=Shipping',
        '-build','-cook',"-map=$Map",'-stage','-pak','-prereqs','-package','-archive',"-archivedirectory=$Archive",'-utf8output')
    $exe = Get-ChildItem -LiteralPath $Archive -Filter StellarShip.exe -Recurse -File | Select-Object -First 1
    if (!$exe) { throw "UAT returned without StellarShip.exe under $Archive" }
    Write-Host "Share the entire packaged directory: $($exe.Directory.FullName)"
    return
}
$launch = '"' + $Project + '" ' + $Map
if ($Action -eq 'Play') {
    $launch += " -game -KestrelProfile=$DisplayProfile -KestrelMaxFPS=$MaxFPS"
    if ($Windowed) { $launch += ' -windowed -ResX=1600 -ResY=900' }
    else { $launch += ' -fullscreen' }
    if ($NoCache) { $launch += " -KestrelNoCache" }
    if ($NoVista) { $launch += " -KestrelNoVista" }
    if ($Stats) { $launch += ' -KestrelStats -ExecCmds="stat unit"' }
}
Start-Process -FilePath $Editor -ArgumentList $launch
