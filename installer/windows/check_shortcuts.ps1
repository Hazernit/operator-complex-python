param(
    [Parameter(Mandatory)][string]$Root,
    [string]$Python = "python",
    [Parameter(Mandatory)][ValidateSet("Before", "Installed", "After")][string]$Phase
)
$ErrorActionPreference = 'Stop'
$links = @(
    (Join-Path ([Environment]::GetFolderPath('Programs')) 'Operator Complex.lnk'),
    (Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'Operator Complex.lnk')
)
$expected = Join-Path $Root 'launcher\OperatorComplex.Launcher.exe'
# Windows Shell may return a long profile path for an 8.3 TEMP directory.
# Compare the actual file identities for both the target and its working directory.
function Test-InstalledItem([string]$ActualPath, [string]$ExpectedPath) {
    if (-not $ActualPath -or -not [IO.Path]::IsPathFullyQualified($ActualPath)) { return $false }
    & $Python -I -c 'import os,sys; sys.exit(0 if os.path.samefile(*sys.argv[1:]) else 1)' $ActualPath $ExpectedPath
    return $LASTEXITCODE -eq 0
}
$shell = New-Object -ComObject WScript.Shell
foreach ($link in $links) {
    if ($Phase -ne 'Installed') {
        if (Test-Path -LiteralPath $link) { throw "Unexpected shortcut during $Phase at $link" }
        continue
    }
    if (-not (Test-Path -LiteralPath $link -PathType Leaf)) { throw "Missing $link" }
    $item = $shell.CreateShortcut($link)
    if ($item.Arguments -or -not (Test-InstalledItem $item.TargetPath $expected) -or
        -not (Test-InstalledItem $item.WorkingDirectory (Split-Path $expected))) {
        throw "Unexpected shortcut at $link. Expected $expected. Got $($item.TargetPath) in $($item.WorkingDirectory), args '$($item.Arguments)'."
    }
}
if ($Phase -ne 'Installed') { return }

# Start through the actual Start menu shortcut, then close only this installed window.
Start-Process -FilePath $links[0]
$deadline = [DateTime]::UtcNow.AddSeconds(45)
do {
    Start-Sleep -Milliseconds 250
    $app = Get-Process -Name 'OperatorComplex.Launcher' -ErrorAction SilentlyContinue |
        Where-Object { $_.MainWindowHandle -ne 0 -and (Test-InstalledItem $_.Path $expected) } | Select-Object -First 1
} until ($app -or [DateTime]::UtcNow -gt $deadline)
if (-not $app) { throw 'The installed Launcher window did not appear' }
Write-Host "Start menu opened the installed Launcher. PID $($app.Id)"
$null = $app.Handle
if (-not $app.CloseMainWindow() -or -not $app.WaitForExit(30000) -or $app.ExitCode -ne 0) {
    throw 'The installed Launcher did not exit normally'
}
