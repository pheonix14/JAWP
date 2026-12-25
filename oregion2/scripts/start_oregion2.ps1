$ErrorActionPreference = "Continue"

Write-Output "[OREGION2] Starting standalone OREGION 2 UE 5.8 project stack..."
if (-not (Get-Process -Name jaws_server -ErrorAction SilentlyContinue)) {
    Start-Process -FilePath "F:\JAWP\JAWS_server\jaws_server.exe" -WorkingDirectory "F:\JAWP\JAWS_server" -WindowStyle Minimized
    Write-Output "  Started jaws_server.exe"
}
$svcRunning = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*oregion2_service.py*" }
if (-not $svcRunning) {
    Start-Process -FilePath "python" -ArgumentList "`"F:\JAWP\oregion2\server\oregion2_service.py`"" -WorkingDirectory "F:\JAWP\oregion2\server" -WindowStyle Minimized
    Write-Output "  Started oregion2_service.py on port 11245"
}
if (-not (Get-Process -Name jaw -ErrorAction SilentlyContinue)) {
    Start-Process -FilePath "F:\JAWP\JAWcore\build\jaw.exe" -ArgumentList "--auto-start" -WorkingDirectory "F:\JAWP\JAWcore\build"
    Write-Output "  Started JAWcore jaw.exe"
}
Start-Process -FilePath "E:\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList "`"F:\JAWP\oregion2\Oregion2.uproject`"" -WorkingDirectory "F:\JAWP\oregion2"
Write-Output "[OREGION2] Launched standalone F:\JAWP\oregion2\Oregion2.uproject"
