// frontwatch.swift - PASSIVE logger (read-only): never hides, activates or touches anything.
// usage: frontwatch <seconds> [interval_ms]   Logs frontmost-app changes and any on-screen window of BlueStacks/m9a.
import AppKit
import CoreGraphics
let names: Set<String> = ["BlueStacks","m9a","M9A"]
let secs = CommandLine.arguments.count > 1 ? Double(CommandLine.arguments[1]) ?? 60 : 60
let ms = CommandLine.arguments.count > 2 ? UInt32(CommandLine.arguments[2]) ?? 200 : 200
let df = DateFormatter(); df.dateFormat = "HH:mm:ss.SSS"
func now() -> String { df.string(from: Date()) }
var lastFront = "", lastWins = ""
var alerts = 0, ticks = 0, frontChanges = 0
let start = Date()
setbuf(stdout, nil)
print("\(now()) START watching \(Int(secs))s every \(ms)ms")
while Date().timeIntervalSince(start) < secs {
    ticks += 1
    let fa = NSWorkspace.shared.frontmostApplication
    let fpath = fa?.executableURL?.path ?? ""
    let front = (fa?.localizedName ?? "?") + " [" + fpath + "]"
    if front != lastFront {
        frontChanges += 1
        let bad = names.contains(fa?.localizedName ?? "") || fpath.contains("/M9A/") || fpath.contains("BlueStacks")
        if bad { alerts += 1 }
        print("\(now()) FRONT -> \(front)\(bad ? "   !!! ALERT: BlueStacks/M9A became frontmost" : "")")
        lastFront = front
    }
    var wins: [String] = []
    if let list = CGWindowListCopyWindowInfo([.optionOnScreenOnly], kCGNullWindowID) as? [[String: Any]] {
        for w in list {
            let owner = w[kCGWindowOwnerName as String] as? String ?? ""
            if names.contains(owner) {
                let b = w[kCGWindowBounds as String] as? [String: Any] ?? [:]
                let alpha = w[kCGWindowAlpha as String] as? Double ?? 1
                if let wd = b["Width"] as? Double, let ht = b["Height"] as? Double, wd > 40, ht > 40, alpha > 0 { wins.append("\(owner) \(Int(wd))x\(Int(ht))") }
            }
        }
    }
    let ws = wins.sorted().joined(separator: "; ")
    if ws != lastWins {
        if !ws.isEmpty { alerts += 1 }
        print("\(now()) ON-SCREEN WINDOWS: \(ws.isEmpty ? "(none)" : ws + "   !!! ALERT: window visible")")
        lastWins = ws
    }
    usleep(ms * 1000)
}
print("\(now()) END ticks=\(ticks) frontChanges=\(frontChanges) alerts=\(alerts)")
