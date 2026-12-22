import AppKit
let id = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "com.now.gg.BlueStacks"
let apps = NSRunningApplication.runningApplications(withBundleIdentifier: id)
for a in apps { print("hide", id, a.processIdentifier, a.hide(), "hidden=", a.isHidden) }
if apps.isEmpty { print("not running") }
