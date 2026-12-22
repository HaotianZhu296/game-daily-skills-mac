import Vision
import AppKit
// usage: ocr <png>  -> prints "x y w h text" (normalized, origin top-left) per line
let path = CommandLine.arguments[1]
guard let img = NSImage(contentsOfFile: path), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { print("cannot load"); exit(1) }
let req = VNRecognizeTextRequest()
req.recognitionLevel = .accurate
req.recognitionLanguages = ["zh-Hans","en-US"]
req.usesLanguageCorrection = false
try VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
for o in req.results ?? [] { if let t = o.topCandidates(1).first { let b = o.boundingBox; print(String(format:"%.3f %.3f %.3f %.3f %@", b.minX, 1-b.maxY, b.width, b.height, t.string)) } }
