// FLOW OCR: Apple Vision text recognition on images. Usage: flow_ocr img1.jpg img2.jpg ...
// Prints one JSON line per image: {"file":..., "lines":[{"text":..., "conf":0.9, "box":[x,y,w,h]}]} (box 0-1, origin top-left)
import Foundation
import Vision
import AppKit

for path in CommandLine.arguments.dropFirst() {
    var lines: [[String: Any]] = []
    if let img = NSImage(contentsOfFile: path), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) {
        let req = VNRecognizeTextRequest()
        req.recognitionLevel = .accurate
        req.usesLanguageCorrection = true
        let h = VNImageRequestHandler(cgImage: cg, options: [:])
        try? h.perform([req])
        for o in req.results ?? [] {
            if let c = o.topCandidates(1).first {
                let b = o.boundingBox
                lines.append(["text": c.string, "conf": c.confidence,
                              "box": [b.origin.x, 1 - b.origin.y - b.height, b.width, b.height]])
            }
        }
    }
    let out: [String: Any] = ["file": path, "lines": lines]
    if let d = try? JSONSerialization.data(withJSONObject: out), let s = String(data: d, encoding: .utf8) { print(s) }
}
