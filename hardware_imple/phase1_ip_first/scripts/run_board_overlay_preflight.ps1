param(
    [string]$BoardIp = "192.168.50.80",
    [string]$User = "xilinx",
    [string]$RemoteDir = "/home/xilinx/phase1_overlay",
    [int]$TcpTimeoutMs = 3000
)

$ErrorActionPreference = "Stop"

function Test-TcpPort {
    param(
        [string]$HostName,
        [int]$Port,
        [int]$TimeoutMs
    )
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $async = $client.BeginConnect($HostName, $Port, $null, $null)
        if (-not $async.AsyncWaitHandle.WaitOne($TimeoutMs, $false)) {
            return $false
        }
        $client.EndConnect($async)
        return $true
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

Write-Host "PHASE1_BOARD_PREFLIGHT_START $User@$BoardIp"

if (!(Get-Command ssh.exe -ErrorAction SilentlyContinue)) {
    throw "ssh.exe not found"
}
Write-Host "OK ssh.exe found"

if (!(Get-Command scp.exe -ErrorAction SilentlyContinue)) {
    throw "scp.exe not found"
}
Write-Host "OK scp.exe found"

if (!(Test-TcpPort -HostName $BoardIp -Port 22 -TimeoutMs $TcpTimeoutMs)) {
    throw "TCP port 22 is not reachable on $BoardIp. Check board power, IP address, Wi-Fi/Ethernet, and firewall."
}
Write-Host "OK TCP 22 reachable"

ssh.exe -o BatchMode=yes -o ConnectTimeout=5 "$User@$BoardIp" "python3 --version && python3 - <<'PY'
try:
    import pynq
    print('OK import pynq')
except Exception as exc:
    print('FAIL import pynq:', repr(exc))
    raise
PY
mkdir -p $RemoteDir
test -w $RemoteDir
echo OK remote_dir_writable $RemoteDir"

Write-Host "PHASE1_BOARD_PREFLIGHT_PASS"
