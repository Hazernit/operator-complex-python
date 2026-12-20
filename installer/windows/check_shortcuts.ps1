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

function Get-InstalledLauncher([int[]]$ExcludedIds) {
    Get-Process -Name 'OperatorComplex.Launcher' -ErrorAction SilentlyContinue |
        Where-Object { $_.Id -notin $ExcludedIds -and (Test-InstalledItem $_.Path $expected) }
}

$existingIds = @(Get-InstalledLauncher | Select-Object -ExpandProperty Id)
$startup = [Diagnostics.Stopwatch]::StartNew()
$app = $null
try {
    $app = Start-Process -FilePath $links[0] -PassThru
}
catch {
    # ShellExecute may launch the shortcut without returning a process handle.
    Write-Host "Start menu launch did not return a process object. $($_.Exception.Message)"
}
if ($null -eq $app -or $app.Id -in $existingIds -or -not (Test-InstalledItem $app.Path $expected)) {
    if ($null -ne $app) { $app.Dispose() }
    $app = $null
    Write-Host 'Looking for one new Launcher in the isolated installer directory'
    do {
        $candidates = @(Get-InstalledLauncher $existingIds)
        if ($candidates.Count -gt 1) {
            throw 'The Start menu shortcut launch has several new matching Launcher processes'
        }
        if ($candidates.Count -eq 1) {
            $app = $candidates[0]
            break
        }
        Start-Sleep -Milliseconds 250
    } while ($startup.ElapsedMilliseconds -lt 45000)
}
if ($null -eq $app) { throw 'The Start menu shortcut did not start a verifiable installed Launcher within 45 seconds' }

$ownsLauncher = $false
try {
    # Capture the handle and recheck the file identity before closing or cleaning up.
    $null = $app.Handle
    $app.Refresh()
    $launcherId = $app.Id
    if ($app.HasExited) { throw "Shortcut process $launcherId exited before startup with code $($app.ExitCode)" }
    if (-not (Test-InstalledItem $app.Path $expected)) {
        throw "Shortcut process $launcherId did not run the expected Launcher at $expected. Got '$($app.Path)'."
    }
    $ownsLauncher = $true
    Write-Host "Start menu launched the installed Launcher. PID $launcherId"

    $remaining = 45000 - $startup.ElapsedMilliseconds
    if ($remaining -le 0 -or -not $app.WaitForInputIdle([int]$remaining)) {
        throw "The installed Launcher PID $launcherId did not become ready for GUI input within 45 seconds"
    }
    do {
        $app.Refresh()
        if ($app.HasExited) { throw "The installed Launcher PID $launcherId exited before opening a window with code $($app.ExitCode)" }
        $window = $app.MainWindowHandle
        if ($window -ne [IntPtr]::Zero) { break }
        Start-Sleep -Milliseconds 250
    } while ($startup.ElapsedMilliseconds -lt 45000)
    if ($window -eq [IntPtr]::Zero) {
        throw "The installed Launcher PID $launcherId did not show a main window within 45 seconds"
    }
    Write-Host "Start menu opened the installed Launcher. PID $launcherId, window $window"
    if (-not $app.CloseMainWindow()) {
        throw "Could not send a normal close request to the installed Launcher PID $launcherId, window $window"
    }
    Write-Host "Sent normal close request to installed Launcher PID $launcherId"
    if (-not $app.WaitForExit(30000)) {
        throw "The installed Launcher PID $launcherId did not exit within 30 seconds after the close request"
    }
    if ($app.ExitCode -ne 0) { throw "The installed Launcher PID $launcherId exited with code $($app.ExitCode)" }
    Write-Host "The installed Launcher PID $launcherId exited normally with code 0"
}
finally {
    try {
        if ($ownsLauncher -and -not $app.HasExited) {
            Write-Warning "Stopping installed Launcher PID $launcherId after the shortcut check failed"
            $app.Kill()
            if (-not $app.WaitForExit(10000)) {
                Write-Warning "Installed Launcher PID $launcherId did not stop within 10 seconds during cleanup"
            }
        }
    }
    catch {
        Write-Warning "Could not clean up installed Launcher PID $launcherId. $($_.Exception.Message)"
    }
    finally {
        $app.Dispose()
    }
}
