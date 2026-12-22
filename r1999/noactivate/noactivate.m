// noactivate.m v2 (2026-12-09) - injected via DYLD_INSERT_LIBRARIES into M9A (MFAAvalonia) and the private BlueStacks copy.
// v1 only swizzled NSWindow/NSApplication base methods. That failed for BlueStacks: Qt's window subclass orders itself
// on screen without going through NSWindow's base methods, and the activation policy was never set through
// setActivationPolicy:, so the app stayed "regular" and got activated by -finishLaunching.
// v2: force Prohibited policy right before finishLaunching/run, and hook every window at init time (including the real
// subclass) so it is transparent, click-through and can never be ordered in, keyed or activated.
#import <AppKit/AppKit.h>
#import <objc/runtime.h>
#include <stdio.h>
#include <stdlib.h>

static int dbg;
static void noop_bool(id self, SEL _cmd, BOOL f) {}
static void noop_void(id self, SEL _cmd) {}
static void noop_id(id self, SEL _cmd, id sender) {}
static BOOL ret_no(id self, SEL _cmd) { return NO; }
static BOOL (*orig_setPolicy)(id, SEL, NSApplicationActivationPolicy);
static BOOL force_prohibited(id self, SEL _cmd, NSApplicationActivationPolicy p) {
    return orig_setPolicy(self, _cmd, NSApplicationActivationPolicyProhibited);
}
static void make_prohibited(id app) { if (orig_setPolicy) orig_setPolicy(app, @selector(setActivationPolicy:), NSApplicationActivationPolicyProhibited); }
static void (*orig_finish)(id, SEL);
static void hook_finish(id self, SEL _cmd) { make_prohibited(self); orig_finish(self, _cmd); make_prohibited(self); if (dbg) fprintf(stderr, "[noactivate] finishLaunching, policy=%ld\n", (long)[self activationPolicy]); }
static void (*orig_run)(id, SEL);
static void hook_run(id self, SEL _cmd) { make_prohibited(self); orig_run(self, _cmd); }

static void guarded_order(id self, SEL _cmd, NSWindowOrderingMode m, NSInteger rel) {
    if (m == NSWindowOut) {
        IMP o = NULL;
        for (Class k = object_getClass(self); k && !o; k = class_getSuperclass(k)) o = (IMP)[(NSValue *)objc_getAssociatedObject(k, "noact_order") pointerValue];
        if (o) ((void(*)(id, SEL, NSWindowOrderingMode, NSInteger))o)(self, _cmd, m, rel);
    }
}
static void guarded_setVisible(id self, SEL _cmd, BOOL v) {}
static void (*orig_setAlpha)(id, SEL, CGFloat);
static void force_alpha(id self, SEL _cmd, CGFloat a) { orig_setAlpha(self, _cmd, 0.0); }

// store the original orderWindow:relativeTo: per class so ordering OUT still works
static IMP repl(Class c, SEL s, IMP n) {
    Method m = class_getInstanceMethod(c, s);
    if (!m) return NULL;
    return class_replaceMethod(c, s, n, method_getTypeEncoding(m)) ?: method_getImplementation(m);
}
static void harden_class(Class c) {
    if (objc_getAssociatedObject(c, "noact_done")) return;
    objc_setAssociatedObject(c, "noact_done", @YES, OBJC_ASSOCIATION_RETAIN);
    IMP o = repl(c, @selector(orderWindow:relativeTo:), (IMP)guarded_order);
    if (o && o != (IMP)guarded_order) objc_setAssociatedObject(c, "noact_order", [NSValue valueWithPointer:(void *)o], OBJC_ASSOCIATION_RETAIN);
    repl(c, @selector(makeKeyAndOrderFront:), (IMP)noop_id);
    repl(c, @selector(orderFront:), (IMP)noop_id);
    repl(c, @selector(orderFrontRegardless), (IMP)noop_void);
    repl(c, @selector(makeKeyWindow), (IMP)noop_void);
    repl(c, @selector(makeMainWindow), (IMP)noop_void);
    repl(c, @selector(setIsVisible:), (IMP)guarded_setVisible);
    repl(c, @selector(canBecomeKeyWindow), (IMP)ret_no);
    repl(c, @selector(canBecomeMainWindow), (IMP)ret_no);
    if (dbg) fprintf(stderr, "[noactivate] hardened window class %s\n", class_getName(c));
}
static void harden_window(NSWindow *w) {
    Class c = object_getClass(w);
    for (Class k = c; k && k != [NSObject class]; k = class_getSuperclass(k)) { harden_class(k); if (k == [NSWindow class]) break; }
    if (orig_setAlpha) orig_setAlpha(w, @selector(setAlphaValue:), 0.0);
    [w setIgnoresMouseEvents:YES];
}
static id (*orig_init)(id, SEL, NSRect, NSWindowStyleMask, NSBackingStoreType, BOOL);
static id hook_init(id self, SEL _cmd, NSRect r, NSWindowStyleMask s, NSBackingStoreType b, BOOL d) {
    id w = orig_init(self, _cmd, r, s, b, d);
    if (w) harden_window(w);
    return w;
}
static id (*orig_init2)(id, SEL, NSRect, NSWindowStyleMask, NSBackingStoreType, BOOL, NSScreen *);
static id hook_init2(id self, SEL _cmd, NSRect r, NSWindowStyleMask s, NSBackingStoreType b, BOOL d, NSScreen *sc) {
    id w = orig_init2(self, _cmd, r, s, b, d, sc);
    if (w) harden_window(w);
    return w;
}
static void swz(Class c, SEL s, IMP n, IMP *orig) {
    Method m = class_getInstanceMethod(c, s);
    if (!m) { if (dbg) fprintf(stderr, "[noactivate] missing %s\n", sel_getName(s)); return; }
    IMP o = method_setImplementation(m, n);
    if (orig) *orig = o;
}
__attribute__((constructor)) static void init(void) {
    dbg = getenv("NOACTIVATE_DEBUG") != NULL;
    unsetenv("DYLD_INSERT_LIBRARIES");
    Class app = [NSApplication class], win = [NSWindow class];
    swz(app, @selector(setActivationPolicy:), (IMP)force_prohibited, (IMP *)&orig_setPolicy);
    swz(app, @selector(finishLaunching), (IMP)hook_finish, (IMP *)&orig_finish);
    swz(app, @selector(run), (IMP)hook_run, (IMP *)&orig_run);
    swz(app, @selector(activateIgnoringOtherApps:), (IMP)noop_bool, NULL);
    swz(app, @selector(activate), (IMP)noop_void, NULL);
    swz(app, @selector(unhide:), (IMP)noop_id, NULL);
    swz(app, @selector(unhideWithoutActivation), (IMP)noop_void, NULL);
    swz(win, @selector(setAlphaValue:), (IMP)force_alpha, (IMP *)&orig_setAlpha);
    swz(win, @selector(initWithContentRect:styleMask:backing:defer:), (IMP)hook_init, (IMP *)&orig_init);
    swz(win, @selector(initWithContentRect:styleMask:backing:defer:screen:), (IMP)hook_init2, (IMP *)&orig_init2);
    harden_class(win);
    if (dbg) fprintf(stderr, "[noactivate] v2 loaded in pid %d\n", getpid());
}
