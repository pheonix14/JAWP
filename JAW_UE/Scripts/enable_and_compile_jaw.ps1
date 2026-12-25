# One-click helper to install VS 2022 Build Tools (if missing), enable the C++ JAW module,
# compile JAWEditor + JAW standalone Win64, and report exact result.
$ErrorActionPreference = 'Stop'
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
if (-not (Test-Path $vswhere)) {
    Write-Host "VS 2022 Build Tools not installed yet."
    Write-Host "Run this in an ADMINISTRATOR PowerShell window:"
    Write-Host '  powershell -ExecutionPolicy Bypass -File "F:\JAWP\JAW_UE\Scripts\install_msvc_f.ps1"'
    exit 2
}

$uprojPath = "F:\JAWP\JAW_UE\JAW.uproject"
if ((Test-Path "F:\JAWP\JAW_UE\Source_PendingMSVC") -and -not (Test-Path "F:\JAWP\JAW_UE\Source")) {
    Move-Item "F:\JAWP\JAW_UE\Source_PendingMSVC" "F:\JAWP\JAW_UE\Source"
}
$json = Get-Content $uprojPath -Raw | ConvertFrom-Json
if (-not $json.Modules) {
    $json | Add-Member -NotePropertyName Modules -NotePropertyValue @(@{
        Name = "JAW"
        Type = "Runtime"
        LoadingPhase = "Default"
    })
    $json | ConvertTo-Json -Depth 10 | Set-Content $uprojPath -Encoding utf8
}

$ini = "F:\JAWP\JAW_UE\Config\DefaultEngine.ini"
$iniTxt = Get-Content $ini -Raw
if ($iniTxt -notmatch "GlobalDefaultGameMode=/Script/JAW.JAWGameMode") {
    $iniTxt = $iniTxt -replace "GameDefaultMap=/Game/Maps/SouthIceland", "GameDefaultMap=/Game/Maps/SouthIceland`r`nGlobalDefaultGameMode=/Script/JAW.JAWGameMode"
    Set-Content -Path $ini -Value $iniTxt -Encoding utf8
}

& "E:\UE_5.8\Engine\Build\BatchFiles\Build.bat" JAWEditor Win64 Development "$uprojPath" -waitmutex
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& "E:\UE_5.8\Engine\Build\BatchFiles\Build.bat" JAW Win64 Development "$uprojPath" -waitmutex
exit $LASTEXITCODE
