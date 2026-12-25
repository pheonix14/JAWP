# Remote start listener for JAWcore World (Android app -> PC TCP :11239)
# When the phone taps START GAME, sends "START_JAW\n", this starts:
#   1) JAWcore (F:\JAWP\JAWcore\build\jaw.exe)
#   2) JAW Unreal Engine 5.8 game (F:\JAWP\JAW_UE\JAW.uproject -game)
param([int]$Port = 11239)

$ErrorActionPreference = "Continue"
$listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Any, $Port)
$listener.Start()
Write-Output "[JAW HOST] Listening on TCP :$Port for START_JAW from phone..."

try {
    while ($true) {
        $client = $listener.AcceptTcpClient()
        try {
            $stream = $client.GetStream()
            $stream.ReadTimeout = 2000
            $buf = New-Object byte[] 128
            $n = $stream.Read($buf, 0, $buf.Length)
            if ($n -gt 0) {
                $cmd = [System.Text.Encoding]::ASCII.GetString($buf, 0, $n).Trim()
                Write-Output "[JAW HOST] Received: $cmd"
                if ($cmd -eq "START_JAW") {
                    if (-not (Get-Process -Name "jaw" -ErrorAction SilentlyContinue)) {
                        Start-Process "F:\JAWP\JAWcore\build\jaw.exe" -WorkingDirectory "F:\JAWP\JAWcore\build"
                    }
                    if (-not (Get-Process -Name "UnrealEditor" -ErrorAction SilentlyContinue)) {
                        Start-Process "E:\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList '"F:\JAWP\JAW_UE\JAW.uproject" /Game/Maps/SouthIceland -game -ResX=1280 -ResY=720 -WINDOWED'
                    }
                    $ok = [System.Text.Encoding]::ASCII.GetBytes("OK_STARTED`n")
                    $stream.Write($ok, 0, $ok.Length)
                } elseif ($cmd -eq "STOP_JAW") {
                    Stop-Process -Name "jaw" -Force -ErrorAction SilentlyContinue
                    $ok = [System.Text.Encoding]::ASCII.GetBytes("OK_STOPPED`n")
                    $stream.Write($ok, 0, $ok.Length)
                }
            }
        } catch {
            Write-Output "[JAW HOST] Client error: $_"
        } finally {
            $client.Close()
        }
    }
} finally {
    $listener.Stop()
}
