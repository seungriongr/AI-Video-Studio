// Read-only: save full-resolution stills of a video at given times (display orientation), JPEG.
// usage: frame_grab <video> <out_prefix> <t1> [t2 ...]   -> <out_prefix>_<t>.jpg
import AVFoundation
import CoreGraphics
import Foundation
import ImageIO
import UniformTypeIdentifiers

let a = CommandLine.arguments
guard a.count >= 4 else { print("usage: frame_grab <video> <out_prefix> <t1> [t2 ...]"); exit(2) }
let gen = AVAssetImageGenerator(asset: AVURLAsset(url: URL(fileURLWithPath: a[1])))
gen.appliesPreferredTrackTransform = true
gen.requestedTimeToleranceBefore = .zero; gen.requestedTimeToleranceAfter = .zero
for ts in a[3...] {
  let t = Double(ts) ?? 0
  let (img, _) = try await gen.image(at: CMTime(seconds: t, preferredTimescale: 600))
  let out = URL(fileURLWithPath: "\(a[2])_\(String(format: "%06.2f", t)).jpg")
  let d = CGImageDestinationCreateWithURL(out as CFURL, UTType.jpeg.identifier as CFString, 1, nil)!
  CGImageDestinationAddImage(d, img, [kCGImageDestinationLossyCompressionQuality: 0.92] as CFDictionary)
  CGImageDestinationFinalize(d); print(out.path)
}
