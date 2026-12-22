import AppKit
let pid = pid_t(CommandLine.arguments[1])!
let secs = Double(CommandLine.arguments[2]) ?? 30
let df = DateFormatter(); df.dateFormat = "HH:mm:ss.SSS"
setbuf(stdout,nil)
var last=""
let st=Date()
while Date().timeIntervalSince(st) < secs {
  var s = "front=\(NSWorkspace.shared.frontmostApplication?.localizedName ?? "?")"
  if let a = NSRunningApplication(processIdentifier: pid) { s += " policy=\(a.activationPolicy.rawValue) hidden=\(a.isHidden) active=\(a.isActive)" } else { s += " (no NSRunningApplication)" }
  if let list = CGWindowListCopyWindowInfo([.optionAll], kCGNullWindowID) as? [[String: Any]] {
    for w in list where (w[kCGWindowOwnerPID as String] as? Int32) == pid {
      let b = w[kCGWindowBounds as String] as? [String: Any] ?? [:]
      let on = w[kCGWindowIsOnscreen as String] as? Bool ?? false
      s += " | win#\(w[kCGWindowNumber as String] ?? 0) L\(w[kCGWindowLayer as String] ?? 0) \(b["Width"] ?? 0)x\(b["Height"] ?? 0)@\(b["X"] ?? 0),\(b["Y"] ?? 0) a=\(w[kCGWindowAlpha as String] ?? 0) on=\(on)"
    }
  }
  if s != last { print(df.string(from: Date()), s); last = s }
  usleep(200_000)
}