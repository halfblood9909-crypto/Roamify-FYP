param([switch]$Auth)
$ErrorActionPreference = 'Stop'
$workspace = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$firebase = Join-Path $workspace 'Tools\node_modules\.bin\firebase.cmd'
if (-not (Test-Path -LiteralPath $firebase)) { throw 'Run npm ci from Tools first.' }
if (-not (Get-Command java -ErrorAction SilentlyContinue)) {
    $portable = Get-ChildItem -LiteralPath (Join-Path $workspace '.local\tools\java21') -Recurse -Filter java.exe -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $portable) { throw 'Java 21 is required. See Docs/local-development.md.' }
    $env:JAVA_HOME = Split-Path (Split-Path $portable.FullName)
    $env:PATH = (Split-Path $portable.FullName) + ';' + $env:PATH
}
$exportPath = Join-Path $workspace '.local\firestore-export'
$services = if ($Auth) { 'firestore,auth' } else { 'firestore' }
$arguments = @('emulators:start','--only',$services,'--project','demo-roamify','--config',(Join-Path $workspace 'firebase.json'),'--export-on-exit',$exportPath)
if (Test-Path -LiteralPath (Join-Path $exportPath 'firebase-export-metadata.json')) { $arguments += @('--import', $exportPath) }
& $firebase @arguments
exit $LASTEXITCODE
