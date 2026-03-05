# activate_conda.ps1
# Run this script once per terminal session to activate the conda environment.
# Usage: . .\activate_conda.ps1
#
# Dot-source this file: . .\activate_conda.ps1

# Step 1: Set TEMP to a path without spaces (fixes conda batch file bug with spaces in username)
$env:TEMP = "C:\temp"
$env:TMP  = "C:\temp"
if (-not (Test-Path "C:\temp")) { New-Item -ItemType Directory -Path "C:\temp" | Out-Null }

# Step 2: Load Conda module directly (bypasses the broken PowerShell profile)
$env:_CONDA_ROOT     = "D:\Miniconda"
$env:CONDA_EXE       = "D:\Miniconda\Scripts\conda.exe"
$env:_CONDA_EXE      = "D:\Miniconda\Scripts\conda.exe"
$env:CONDA_PYTHON_EXE = "D:\Miniconda\python.exe"

if (-not (Get-Module -Name Conda)) {
    Import-Module "D:\Miniconda\shell\condabin\Conda.psm1" -ArgumentList @{ChangePs1 = $True}
}

# Step 3: Activate the environment
conda activate voicesentiment

Write-Host "Conda env activated: voicesentiment (Python 3.10)" -ForegroundColor Green
