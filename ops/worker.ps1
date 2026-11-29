param(
    [Parameter(Mandatory)][string]$Task,
    [Parameter(Mandatory)][string]$Base,
    [Parameter(Mandatory)][string[]]$AllowedPath
)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$taskPath = (Resolve-Path -LiteralPath $Task).Path
$taskText = Get-Content -LiteralPath $taskPath -Raw
if ([string]::IsNullOrWhiteSpace($taskText)) { throw 'The task file is empty.' }
$binaryPath = Join-Path $repo 'state/opencode-v1.19.6/opencode.exe'
if (!(Test-Path -LiteralPath $binaryPath -PathType Leaf)) {
    $binaryPath = (Get-Command opencode -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
}
$version = (& $binaryPath --version | Out-String).Trim()
if ($version -notmatch '(^|\s)v?1\.19\.6($|\s)') { throw "Expected OpenCode v1.19.6, found $version" }

$paths = foreach ($item in $AllowedPath) {
    $path = $item.Replace('\', '/').TrimEnd('/')
    if ($path -notmatch '^[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)*$' -or $path -match '(^|/)\.\.(/|$)') {
        throw "Invalid allowed path: $item"
    }
    $path
}
$revision = (& git -C $repo rev-parse --verify "$Base^{commit}" 2>$null | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $revision -notmatch '^[0-9a-f]{40}$') { throw 'Base must identify an existing commit.' }
$job = Join-Path ([IO.Path]::GetTempPath()) ('null-current-worker-' + [Guid]::NewGuid().ToString('N'))
$checkout = Join-Path $job 'checkout'
New-Item -ItemType Directory -Path $job | Out-Null
& git clone --no-hardlinks --no-checkout -- $repo $checkout
if ($LASTEXITCODE -ne 0) { throw "Clone failed; job preserved at $job" }
& git -C $checkout checkout --detach $revision
if ($LASTEXITCODE -ne 0) { throw "Checkout failed; job preserved at $job" }

$edit = @{ '*' = 'deny' }
foreach ($path in $paths) { $edit[$path] = 'allow'; $edit["$path/*"] = 'allow' }
$config = @{
    '$schema' = 'https://opencode.ai/config.json'
    model = 'opencode-go/glm-5.3-flash'
    autoupdate = $false
    permission = @{
        '*' = 'deny'; read = 'allow'; glob = 'allow'; grep = 'allow'; edit = $edit
        bash = 'deny'; task = 'deny'; webfetch = 'deny'; websearch = 'deny'; external_directory = 'deny'
    }
}
$configPath = Join-Path $job 'worker-config.json'
$config | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $configPath -Encoding utf8NoBOM
$prompt = "Work only in these paths: $($paths -join ', '). Do not execute commands, use external services, or access credentials. Complete this task and report changed files and verification limits:`n`n$taskText"
$encodedPrompt = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($prompt))
$runner = @'
param($Executable, $Directory, $EncodedPrompt, $ConfigPath)
$prompt = [Text.Encoding]::Unicode.GetString([Convert]::FromBase64String($EncodedPrompt))
$env:OPENCODE_CONFIG = $ConfigPath
$env:OPENCODE_DISABLE_EXTERNAL_SKILLS = 'true'
$env:OPENCODE_DISABLE_PROJECT_CONFIG = 'true'
Set-Location -LiteralPath $Directory
& $Executable run $prompt
exit $LASTEXITCODE
'@
$runnerPath = Join-Path $job 'run.ps1'
$runner | Set-Content -LiteralPath $runnerPath -Encoding utf8NoBOM
$stdout = Join-Path $job 'output.txt'
$stderr = Join-Path $job 'error.txt'
$shell = (Get-Process -Id $PID).Path
$process = Start-Process -FilePath $shell -ArgumentList @('-NoProfile', '-File', ('"' + $runnerPath + '"'), '-Executable', ('"' + $binaryPath + '"'), '-Directory', ('"' + $checkout + '"'), '-EncodedPrompt', $encodedPrompt, '-ConfigPath', ('"' + $configPath + '"')) -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru
if (!$process.WaitForExit(900000)) {
    $process.Kill($true)
    $process.WaitForExit()
    throw "Worker timed out. Inspect the preserved checkout at $checkout"
}
$process.Refresh()
$exitCode = $process.ExitCode
$changed = @(& git -C $checkout status --porcelain=v1 --untracked-files=all)
$outside = @($changed | Where-Object {
    $changedPath = $_.Substring(3).Trim('"').Replace('\', '/')
    -not @($paths | Where-Object { $changedPath -eq $_ -or $changedPath.StartsWith("$_/") }).Count
})
& git -C $checkout status --short --untracked-files=all
& git -C $checkout diff --stat
Write-Output "Checkout: $checkout"
Write-Output "Output: $stdout"
Write-Output "Errors: $stderr"
if ($exitCode -ne 0) { throw "OpenCode exited with code $exitCode. The checkout is preserved." }
if ($outside.Count) { throw "Changes outside the requested paths were detected. The checkout is preserved at $checkout" }
