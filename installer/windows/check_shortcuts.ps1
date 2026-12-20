param(
    [Parameter(Mandatory)][string]$Root,
    [Parameter(Mandatory)][ValidateSet("Before", "Installed", "After")][string]$Phase
)
$ErrorActionPreference = 'Stop'
$links = @(
    (Join-Path ([Environment]::GetFolderPath('Programs')) 'Operator Complex.lnk'),
    (Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'Operator Complex.lnk')
)
$expected = Join-Path $Root 'launcher\OperatorComplex.Launcher.exe'
$shell = New-Object -ComObject WScript.Shell
foreach ($link in $links) {
    if ($Phase -ne 'Installed') {
        if (Test-Path -LiteralPath $link) { throw "Unexpected shortcut during $Phase at $link" }
        continue
    }
    if (-not (Test-Path -LiteralPath $link -PathType Leaf)) { throw "Missing $link" }
    $item = $shell.CreateShortcut($link)
    if ($item.TargetPath -ne $expected -or $item.Arguments -or $item.WorkingDirectory -ne (Split-Path $expected)) {
        throw "Unexpected shortcut destination or parameters at $link"
    }
}
if ($Phase -ne 'Installed') { return }

# Start through the actual Start menu shortcut, then close only this installed window.
Start-Process -FilePath $links[0]
$deadline = [DateTime]::UtcNow.AddSeconds(45)
do {
    Start-Sleep -Milliseconds 250
    $app = Get-Process -Name 'OperatorComplex.Launcher' -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -eq $expected -and $_.MainWindowHandle -ne 0 } | Select-Object -First 1
} until ($app -or [DateTime]::UtcNow -gt $deadline)
if (-not $app) { throw 'The installed Launcher window did not appear' }
Write-Host "Start menu opened the installed Launcher. PID $($app.Id)"
$null = $app.Handle
if (-not $app.CloseMainWindow() -or -not $app.WaitForExit(30000) -or $app.ExitCode -ne 0) {
    throw 'The installed Launcher did not exit normally'
}
