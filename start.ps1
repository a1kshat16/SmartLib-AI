param(
    [switch]$Mobile,
    [string]$LanIP = '',
    [string]$HttpsCert = '',
    [string]$HttpsKey = ''
)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$Python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $Python)) { throw 'Run setup.ps1 first.' }
$RunArgs = @('-m', 'scripts.run_all')
if ($Mobile) {
    if (-not $LanIP) {
        $Addresses = @(Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway -and $_.NetAdapter.Status -eq 'Up' } |
            ForEach-Object { $_.IPv4Address.IPAddress } |
            Where-Object { $_ -match '^(10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[01])\.)' } | Sort-Object -Unique)
        if ($Addresses.Count -eq 0) { throw 'Could not detect a private IPv4. Run ipconfig and use -Mobile -LanIP YOUR_WIFI_IPV4.' }
        if ($Addresses.Count -eq 1) { $LanIP = $Addresses[0] }
        else {
            Write-Host 'Choose the IPv4 address of the same Wi-Fi network as your phone:'
            for ($i = 0; $i -lt $Addresses.Count; $i++) { Write-Host "$($i + 1). $($Addresses[$i])" }
            [int]$Choice = 0
            if (-not [int]::TryParse((Read-Host 'Number'), [ref]$Choice) -or $Choice -lt 1 -or $Choice -gt $Addresses.Count) { throw 'Invalid choice.' }
            $LanIP = $Addresses[$Choice - 1]
        }
    }
    $LocalIPs = @(Get-NetIPAddress -AddressFamily IPv4 | Select-Object -ExpandProperty IPAddress)
    if ($LocalIPs -notcontains $LanIP) { throw 'LAN IP does not belong to this laptop.' }
    $RunArgs += @('--host', $LanIP)
    if (-not $HttpsCert -and -not $HttpsKey) {
        Write-Warning 'Mobile HTTP is demo-only. Use test data on your own trusted Wi-Fi. Use HTTPS for real accounts and live in-browser camera.'
        $RunArgs += '--allow-insecure-lan'
    }
} elseif ($LanIP) { throw 'Use -Mobile with -LanIP.' }
if ($HttpsCert -or $HttpsKey) {
    if (-not $HttpsCert -or -not $HttpsKey) { throw 'Supply both -HttpsCert and -HttpsKey.' }
    $RunArgs += @('--cert', $HttpsCert, '--key', $HttpsKey)
}
docker compose up -d --wait
if ($LASTEXITCODE -ne 0) { throw 'Docker services failed to start.' }
& $Python @RunArgs
