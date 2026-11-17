param(
    [Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9/_.?=&%-]*$')][string]$Path,
    [ValidateSet('Get','Post','Put','Patch','Delete')][string]$Method = 'Get',
    [string]$BodyFile
)
$ErrorActionPreference = 'Stop'
$credentialFile = Join-Path $PSScriptRoot '../state/paperclip-operator.xml'
if (!(Test-Path -LiteralPath $credentialFile)) { throw 'Paperclip operator login is missing. Pair the CLI once; see ops/paperclip.md.' }
$credential = Import-Clixml -LiteralPath $credentialFile
if ($credential.ExpiresAt -and [datetime]$credential.ExpiresAt -le [datetime]::UtcNow) { throw 'Paperclip operator login expired. Pair again.' }

# Each call owns its tunnel. A failed bind must never send a credential to another local service.
$listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0)
$listener.Start()
$port = $listener.LocalEndpoint.Port
$listener.Stop()
$sshError = [IO.Path]::GetTempFileName()
$tunnel = $null
try {
    $tunnel = Start-Process ssh -ArgumentList @('-N','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ExitOnForwardFailure=yes','-o','ConnectTimeout=10','-L',"127.0.0.1:${port}:127.0.0.1:3100",'bubuntu') -WindowStyle Hidden -PassThru -RedirectStandardError $sshError
    $ready = $false
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        if ($tunnel.HasExited) { throw ('SSH tunnel failed: ' + (Get-Content $sshError -Raw)) }
        try {
            $health = Invoke-RestMethod "http://127.0.0.1:$port/api/health" -TimeoutSec 1
            if ($health.status -eq 'ok' -and !$tunnel.HasExited) { $ready = $true; break }
        } catch { Start-Sleep -Milliseconds 200 }
    }
    if (!$ready -or $tunnel.HasExited) { throw 'Paperclip tunnel did not become ready.' }
    $token = [Net.NetworkCredential]::new('', $credential.Token).Password
    $request = @{
        Uri = "http://127.0.0.1:$port/api/$Path"
        Method = $Method
        Headers = @{Authorization = 'Bearer ' + $token}
        ContentType = 'application/json'
        MaximumRedirection = 0
        TimeoutSec = 120
    }
    if ($BodyFile) { $request.Body = Get-Content -LiteralPath $BodyFile -Raw }
    Invoke-RestMethod @request
} finally {
    $token = $null
    if ($tunnel -and !$tunnel.HasExited) { Stop-Process -Id $tunnel.Id }
    Remove-Item -LiteralPath $sshError -ErrorAction SilentlyContinue
}
