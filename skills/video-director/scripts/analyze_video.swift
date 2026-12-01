// Read-only video analysis with Apple AVFoundation (no ffmpeg needed).
// usage: swift analyze_video.swift <video> <outDir> [metricStep=0.5] [sheetStep=2]
// Writes: metrics.csv (t, sharpness, motion), sheet_XX.jpg contact sheets with timecodes.
import AVFoundation
import CoreGraphics
import CoreText
import Foundation
import ImageIO
import UniformTypeIdentifiers

let a = CommandLine.arguments
guard a.count >= 3 else { print("usage: analyze_video <video> <outDir>"); exit(1) }
let src = URL(fileURLWithPath: a[1]), out = URL(fileURLWithPath: a[2])
let metricStep = a.count > 3 ? Double(a[3])! : 0.5
let sheetStep = a.count > 4 ? Double(a[4])! : 2.0
try FileManager.default.createDirectory(at: out, withIntermediateDirectories: true)

let asset = AVURLAsset(url: src)
let dur = try await asset.load(.duration).seconds
let gen = AVAssetImageGenerator(asset: asset)
gen.appliesPreferredTrackTransform = true
gen.requestedTimeToleranceBefore = .zero
gen.requestedTimeToleranceAfter = .zero
gen.maximumSize = CGSize(width: 240, height: 426)

func gray(_ img: CGImage, w: Int, h: Int) -> [UInt8] {
  var buf = [UInt8](repeating: 0, count: w * h)
  let ctx = CGContext(data: &buf, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w,
                      space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue)!
  ctx.draw(img, in: CGRect(x: 0, y: 0, width: w, height: h))
  return buf
}
// variance of the Laplacian: low = blurry
func sharpness(_ g: [UInt8], w: Int, h: Int) -> Double {
  var sum = 0.0, sq = 0.0, n = 0.0
  for y in 1..<(h - 1) { for x in 1..<(w - 1) {
    let i = y * w + x
    let v = 4 * Double(g[i]) - Double(g[i - 1]) - Double(g[i + 1]) - Double(g[i - w]) - Double(g[i + w])
    sum += v; sq += v * v; n += 1 } }
  let m = sum / n; return sq / n - m * m
}

let W = 120, H = 213
var csv = "t,sharpness,motion\n"
var prev: [UInt8]? = nil
var sheetFrames: [(Double, CGImage)] = []
var t = 0.0
while t < dur - 0.05 {
  if let (img, _) = try? await gen.image(at: CMTime(seconds: t, preferredTimescale: 600)) {
    let g = gray(img, w: W, h: H)
    var motion = 0.0
    if let p = prev { var s = 0; for i in 0..<g.count { s += abs(Int(g[i]) - Int(p[i])) }; motion = Double(s) / Double(g.count) }
    prev = g
    csv += String(format: "%.1f,%.1f,%.2f\n", t, sharpness(g, w: W, h: H), motion)
    if t.truncatingRemainder(dividingBy: sheetStep) < 0.001 { sheetFrames.append((t, img)) }
  }
  t += metricStep
}
try csv.write(to: out.appendingPathComponent("metrics.csv"), atomically: true, encoding: .utf8)

// contact sheets: 5 x 3 tiles with mm:ss labels
let cols = 5, rows = 3, tw = 240, th = 426, pad = 6, label = 30
let per = cols * rows
for (si, start) in stride(from: 0, to: sheetFrames.count, by: per).enumerated() {
  let sw = cols * (tw + pad) + pad, sh = rows * (th + label + pad) + pad
  let ctx = CGContext(data: nil, width: sw, height: sh, bitsPerComponent: 8, bytesPerRow: 0,
                      space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
  ctx.setFillColor(CGColor(red: 0.08, green: 0.08, blue: 0.1, alpha: 1)); ctx.fill(CGRect(x: 0, y: 0, width: sw, height: sh))
  for (k, (ft, img)) in sheetFrames[start..<min(start + per, sheetFrames.count)].enumerated() {
    let c = k % cols, r = k / cols
    let x = pad + c * (tw + pad), yTop = pad + r * (th + label + pad)
    let y = sh - yTop - label - th
    ctx.draw(img, in: CGRect(x: x, y: y, width: tw, height: th))
    let txt = String(format: "%02d:%04.1f", Int(ft) / 60, ft.truncatingRemainder(dividingBy: 60))
    let font = CTFontCreateWithName("Menlo-Bold" as CFString, 22, nil)
    let attr = NSAttributedString(string: txt, attributes: [NSAttributedString.Key(kCTFontAttributeName as String): font,
      NSAttributedString.Key(kCTForegroundColorAttributeName as String): CGColor(red: 1, green: 0.8, blue: 0.2, alpha: 1)])
    ctx.textPosition = CGPoint(x: x + 4, y: y + th + 6)
    CTLineDraw(CTLineCreateWithAttributedString(attr), ctx)
  }
  let dst = out.appendingPathComponent(String(format: "sheet_%02d.jpg", si + 1))
  let d = CGImageDestinationCreateWithURL(dst as CFURL, UTType.jpeg.identifier as CFString, 1, nil)!
  CGImageDestinationAddImage(d, ctx.makeImage()!, [kCGImageDestinationLossyCompressionQuality: 0.8] as CFDictionary)
  CGImageDestinationFinalize(d)
}
print(String(format: "duration %.2fs, %d metric samples, %d sheet frames", dur, csv.split(separator: "\n").count - 1, sheetFrames.count))
