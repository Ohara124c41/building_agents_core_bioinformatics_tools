Param(
    [string]$PythonExe = "python"
)

$ErrorActionPreference = "Stop"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$projectRoot = Resolve-Path (Join-Path $scriptDir "..")

& $PythonExe -m pip install --upgrade pip
& $PythonExe -m pip install -r (Join-Path $projectRoot "requirements.txt")
