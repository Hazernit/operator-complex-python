import AppKit
import CoreGraphics

let arguments = Array(CommandLine.arguments.dropFirst())
switch arguments.first {
case "windows":
    let rows = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements],
                                         kCGNullWindowID) as? [[String: Any]] ?? []
    let windows = rows.compactMap { row -> [String: Int]? in
        guard row[kCGWindowLayer as String] as? Int == 0,
              let pid = row[kCGWindowOwnerPID as String] as? Int,
              let id = row[kCGWindowNumber as String] as? Int,
              let raw = row[kCGWindowBounds as String] as? [String: Any],
              let bounds = CGRect(dictionaryRepresentation: raw as CFDictionary) else { return nil }
        return ["pid": pid, "id": id, "x": Int(bounds.minX), "y": Int(bounds.minY),
                "width": Int(bounds.width), "height": Int(bounds.height)]
    }
    let data = try JSONSerialization.data(withJSONObject: windows)
    FileHandle.standardOutput.write(data)
case "click":
    guard arguments.count == 4, let pid = Int32(arguments[1]),
          let x = Double(arguments[2]), let y = Double(arguments[3]) else { exit(2) }
    let active = NSRunningApplication(processIdentifier: pid)?.activate() ?? false
    Thread.sleep(forTimeInterval: 0.3)
    let point = CGPoint(x: x, y: y)
    print("Cocoa click at \(point), activated=\(active), event access=\(CGPreflightPostEventAccess())")
    guard let move = CGEvent(mouseEventSource: nil, mouseType: .mouseMoved,
                             mouseCursorPosition: point, mouseButton: .left),
          let down = CGEvent(mouseEventSource: nil, mouseType: .leftMouseDown,
                             mouseCursorPosition: point, mouseButton: .left),
          let up = CGEvent(mouseEventSource: nil, mouseType: .leftMouseUp,
                           mouseCursorPosition: point, mouseButton: .left) else { exit(1) }
    // The Quartz mouse events go to the GUI session running the actual Launcher.
    move.post(tap: .cghidEventTap)
    Thread.sleep(forTimeInterval: 0.1)
    down.post(tap: .cghidEventTap)
    Thread.sleep(forTimeInterval: 0.1)
    up.post(tap: .cghidEventTap)
default:
    exit(2)
}
