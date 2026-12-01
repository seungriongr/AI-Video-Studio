// Read-only: grab frames at given times into one labelled contact sheet (larger tiles for reading signs).
// usage: frames_sheet <video> <out.jpg> <tileWidth> <t1> <t2> ...
import AVFoundation
import CoreGraphics
import CoreText
import Foundation
import ImageIO
import UniformTypeIdentifiers

let a = CommandLine.arguments
let src = URL(fileURLWithPath: a[1]), dst = URL(fileURLWithPath: a[2])
let tw = Int(a[3])!
let vt = try await AVURLAsset(url: src).loadTracks(withMediaType: .video).first!
let ns = try await vt.load(.naturalSize), tf = try await vt.load(.preferredTransform)
let disp = CGRect(origin: .zero, size: ns).applying(tf)
let th = Int(Double(tw) * abs(disp.height) / abs(disp.width))
let times = a[4...].map { Double($0)! }
let gen = AVAssetImageGenerator(asset: AVURLAsset(url: src))
gen.appliesPreferredTrackTransform = true
gen.requestedTimeToleranceBefore = .zero
gen.requestedTimeToleranceAfter = .zero
gen.maximumSize = CGSize(width: tw, height: th)

let cols = min(4, times.count), rows = (times.count + cols - 1) / cols, pad = 6, label = 34
let sw = cols * (tw + pad) + pad, sh = rows * (th + label + pad) + pad
let ctx = CGContext(data: nil, width: sw, height: sh, bitsPerComponent: 8, bytesPerRow: 0,
                    space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
ctx.setFillColor(CGColor(red: 0.08, green: 0.08, blue: 0.1, alpha: 1)); ctx.fill(CGRect(x: 0, y: 0, width: sw, height: sh))
for (k, t) in times.enumerated() {
  guard let (img, _) = try? await gen.image(at: CMTime(seconds: t, preferredTimescale: 600)) else { continue }
  let c = k % cols, r = k / cols
  let x = pad + c * (tw + pad), y = sh - (pad + r * (th + label + pad)) - label - th
  ctx.draw(img, in: CGRect(x: x, y: y, width: tw, height: th))
  let txt = String(format: "%02d:%04.1f", Int(t) / 60, t.truncatingRemainder(dividingBy: 60))
  let font = CTFontCreateWithName("Menlo-Bold" as CFString, 26, nil)
  let attr = NSAttributedString(string: txt, attributes: [NSAttributedString.Key(kCTFontAttributeName as String): font,
    NSAttributedString.Key(kCTForegroundColorAttributeName as String): CGColor(red: 1, green: 0.8, blue: 0.2, alpha: 1)])
  ctx.textPosition = CGPoint(x: x + 4, y: y + th + 6)
  CTLineDraw(CTLineCreateWithAttributedString(attr), ctx)
}
let d = CGImageDestinationCreateWithURL(dst as CFURL, UTType.jpeg.identifier as CFString, 1, nil)!
CGImageDestinationAddImage(d, ctx.makeImage()!, [kCGImageDestinationLossyCompressionQuality: 0.85] as CFDictionary)
CGImageDestinationFinalize(d)
print("wrote", dst.path)
