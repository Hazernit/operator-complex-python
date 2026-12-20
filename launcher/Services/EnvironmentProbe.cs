using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading;
using System.Threading.Tasks;

namespace OperatorComplex.Launcher.Services;

internal record ToolResult(int ExitCode, string Text)
{
    internal bool Ok => ExitCode == 0;
}

internal interface ISystemTools
{
    bool Exists(string path);
    Task<ToolResult> RunAsync(string program, string[] arguments, CancellationToken token,
        bool packageTransaction = false, bool handoff = false);
}

internal sealed class SystemTools : ISystemTools
{
    public bool Exists(string path) => File.Exists(path);

    public async Task<ToolResult> RunAsync(string program, string[] arguments, CancellationToken token,
        bool packageTransaction = false, bool handoff = false)
    {
        token.ThrowIfCancellationRequested();
        var info = new ProcessStartInfo(program)
        {
            UseShellExecute = false, CreateNoWindow = true,
            WorkingDirectory = Path.GetDirectoryName(program)!,
            RedirectStandardInput = true, RedirectStandardOutput = !handoff, RedirectStandardError = !handoff
        };
        foreach (var arg in arguments) info.ArgumentList.Add(arg);
        // No shell startup files, development overlays, user hooks or Python from a virtualenv.
        if (OperatingSystem.IsLinux())
        {
            info.Environment.Clear();
            foreach (var key in new[] { "HOME", "USER", "DISPLAY", "XAUTHORITY", "WAYLAND_DISPLAY",
                         "XDG_RUNTIME_DIR", "XDG_SESSION_TYPE", "DBUS_SESSION_BUS_ADDRESS",
                         "LIBGL_ALWAYS_SOFTWARE", "__GLX_VENDOR_LIBRARY_NAME", "DRI_PRIME" })
                if (Environment.GetEnvironmentVariable(key) is { } value) info.Environment[key] = value;
            info.Environment["PATH"] = "/usr/bin:/bin";
            info.Environment["LC_ALL"] = "C.UTF-8";
        }
        try
        {
            using var process = Process.Start(info) ?? throw new InvalidOperationException();
            process.StandardInput.Close();
            if (handoff)
            {
                // A GUI in WSLg may outlive the native welcome window. Never end the distribution.
                await Task.WhenAny(process.WaitForExitAsync(), Task.Delay(1500));
                return process.HasExited ? new(process.ExitCode, "") : new(0, "");
            }
            // WSL emits UTF-16 for --list, but forwards the guest program's UTF-8 output.
            var output = DrainAsync(process.StandardOutput.BaseStream,
                arguments.FirstOrDefault() == "--list", 512 * 1024);
            var errors = DrainAsync(process.StandardError.BaseStream, false, 0);
            using var timeout = CancellationTokenSource.CreateLinkedTokenSource(token);
            // Once authentication is requested, dpkg must finish under its own control.
            if (!packageTransaction) timeout.CancelAfter(TimeSpan.FromSeconds(45));
            try
            {
                await process.WaitForExitAsync(packageTransaction ? CancellationToken.None : timeout.Token);
                await Task.WhenAll(output, errors).WaitAsync(packageTransaction ? CancellationToken.None : timeout.Token);
                return new(process.ExitCode, await output);
            }
            catch (OperationCanceledException) when (!packageTransaction)
            {
                try { if (!process.HasExited) process.Kill(entireProcessTree: OperatingSystem.IsLinux()); }
                catch (Exception ex) when (ex is Win32Exception or InvalidOperationException or NotSupportedException) { }
                token.ThrowIfCancellationRequested();
                return new(-2, "");
            }
        }
        catch (Exception ex) when (ex is IOException or Win32Exception or UnauthorizedAccessException or InvalidOperationException)
        {
            return new(-1, "");
        }
    }

    private static async Task<string> DrainAsync(Stream source, bool wslList, int limit)
    {
        using var buffer = new MemoryStream();
        var chunk = new byte[8192];
        var overflow = false;
        int n;
        while ((n = await source.ReadAsync(chunk)) > 0)
        {
            if (buffer.Length + n > limit) overflow = true;
            if (!overflow) buffer.Write(chunk, 0, n);
        }
        if (overflow) return "";
        var bytes = buffer.ToArray();
        var encoding = wslList && bytes.Contains((byte)0) ? Encoding.Unicode : Encoding.UTF8;
        return encoding.GetString(bytes).TrimStart('\uFEFF');
    }
}

internal static class EnvironmentProbe
{
    // One fixed diagnostic, shared by local Ubuntu and the explicitly selected Linux guest.
    // No directory, file name, distribution name or user input is interpolated into shell code.
    internal const string Linux = """
        export PATH=/usr/bin:/bin LC_ALL=C.UTF-8 PYTHONDONTWRITEBYTECODE=1
        cd / || exit 1
        if [ -r /etc/os-release ]; then . /etc/os-release; fi
        printf 'os=%s\nversion=%s\narch=%s\n' "$ID" "$VERSION_ID" "$(uname -m)"
        [ "$ID" = ubuntu ] && [ "$VERSION_ID" = 24.04 ] || exit 0
        test -x /usr/bin/setpriv && echo guard=1
        test -x /usr/bin/pkexec && echo polkit=1
        grep -qi 'microsoft-standard-WSL2\|WSL2' /proc/sys/kernel/osrelease && echo wsl2=1
        test -d /mnt/wslg && echo wslg=1
        test -n "$DISPLAY$WAYLAND_DISPLAY" && echo display=1
        test -x /opt/operator-complex/launcher/OperatorComplex.Launcher && echo guest_launcher=1
        test -x /usr/bin/python3 || exit 0
        /usr/bin/python3 -IB - <<'GRAPHICS'
        import sys, ctypes, json
        print("python=" + ".".join(map(str,sys.version_info[:3])),flush=True)
        try:
            with open('/opt/operator-complex/launcher/RELEASE_INFO.json','rb') as f:
                print("tag=" + json.loads(f.read(4096))['tag'],flush=True)
        except Exception: pass
        try:
            import gi
            gi.require_version("Gtk","3.0")
            from gi.repository import Gtk
            # The X11 root window may lack a compatible GL visual. Realize an
            # unmapped surface and request the first core version above 3.3.
            window=Gtk.Window()
            try:
                window.realize()
                ctx=window.get_window().create_gl_context()
                ctx.set_use_es(False)
                ctx.set_required_version(4,0)
                ctx.realize()
                ctx.make_current()
                gl=ctypes.CDLL("libGL.so.1")
                gl.glGetString.restype=ctypes.c_char_p
                print("gl=" + gl.glGetString(0x1F02).decode().split()[0])
                print("software=" + str(int(any(s in gl.glGetString(0x1F01).lower() for s in (b'llvmpipe',b'softpipe',b'swrast')))))
                ctx.clear_current()
            finally:
                window.destroy()
        except Exception: pass
        GRAPHICS
        if [ -x /usr/bin/glxinfo ] && [ -n "$DISPLAY" ]; then
          timeout 6 /usr/bin/glxinfo -B 2>/dev/null | awk '/^OpenGL core profile version string:/{print "glx=" $6; exit}'
        fi
        if [ -f /opt/ros/jazzy/setup.bash ]; then
          source /opt/ros/jazzy/setup.bash >/dev/null 2>&1 || exit 0
          test "$ROS_DISTRO" = jazzy && echo ros=1
          if command -v gz >/dev/null; then
            timeout 8 gz sim --force-version 8 --versions 2>/dev/null | awk '/^8\./ {print "sim=" $1; exit}'
            timeout 8 gz sdf --versions 2>/dev/null | awk '/^14\./ {print "sdf=" $1; exit}'
          fi
          /usr/bin/python3 -sPB - <<'MODULES'
        import os
        try:
            from gz.transport13 import Node
            from gz.msgs10.altimeter_pb2 import Altimeter
            from gz.msgs10.imu_pb2 import IMU
            from gz.msgs10.magnetometer_pb2 import Magnetometer
            from gz.msgs10.odometry_pb2 import Odometry
            from gz.msgs10.world_stats_pb2 import WorldStatistics
            from gz.msgs10.boolean_pb2 import Boolean
            from gz.msgs10.world_control_pb2 import WorldControl
            print("transport=1")
        except Exception: pass
        try:
            from nav_msgs.msg import Odometry
            from rclpy.utilities import get_available_rmw_implementations
            if 'rmw_fastrtps_cpp' in get_available_rmw_implementations() and os.access('/opt/ros/jazzy/lib/ros_gz_bridge/parameter_bridge',os.X_OK):
                print("bridge=1")
        except Exception: pass
        MODULES
        fi
        exit 0
        """;

    internal static Dictionary<string, string> Fields(string text)
    {
        var fields = new Dictionary<string, string>(StringComparer.Ordinal);
        foreach (var line in text.Split('\n', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries))
        {
            var pair = line.Split('=', 2);
            if (pair.Length == 2 && pair[1].Length is > 0 and < 120 &&
                pair[1].All(c => char.IsAsciiLetterOrDigit(c) || c is '.' or '_' or '-'))
                fields[pair[0]] = pair[1];
        }
        return fields;
    }
}
