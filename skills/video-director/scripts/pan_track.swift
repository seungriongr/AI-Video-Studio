// Read-only: estimate horizontal camera pan between frames (column-profile matching on the upper half).
// Positive shift = image content moved right = camera turned LEFT. Negative = camera turned RIGHT.
// usage: pan_track <video> <step> -> prints t, shift(px @160 wide), cumulative
import AVFoundation
import CoreGraphics
import Foundation

let a = CommandLine.arguments
let asset = AVURLAsset(url: URL(fileURLWithPath: a[1]))
let step = Double(a[2])!
let dur = try await asset.load(.duration).seconds
let gen = AVAssetImageGenerator(asset: asset)
gen.appliesPreferredTrackTransform = true
gen.requestedTimeToleranceBefore = .zero
gen.requestedTimeToleranceAfter = .zero
let W = 160, H = 283
gen.maximumSize = CGSize(width: W, height: H)

func profile(_ img: CGImage) -> [Double] {
  var buf = [UInt8](repeating: 0, count: W * H)
  let ctx = CGContext(data: &buf, width: W, height: H, bitsPerComponent: 8, bytesPerRow: W,
                      space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue)!
  ctx.draw(img, in: CGRect(x: 0, y: 0, width: W, height: H))
  // buffer row 0 = top of image; use rows 10%..50% (buildings/sky edge, fewer passers-by)
  var p = [Double](repeating: 0, count: W)
  for y in Int(Double(H) * 0.1)..<Int(Double(H) * 0.5) { for x in 0..<W { p[x] += Double(buf[y * W + x]) } }
  // use gradient so brightness changes do not dominate
  var g = [Double](repeating: 0, count: W)
  for x in 1..<W { g[x] = p[x] - p[x - 1] }
  return g
}
func bestShift(_ a: [Double], _ b: [Double], maxS: Int = 40) -> Int {
  var best = 0, bestScore = -Double.infinity
  for s in -maxS...maxS {
    var sc = 0.0, n = 0
    for x in 0..<W { let xs = x - s; if xs >= 0 && xs < W { sc += a[xs] * b[x]; n += 1 } }
    sc /= Double(max(n, 1)); if sc > bestScore { bestScore = sc; best = s }
  }
  return best
}
var prev: [Double]? = nil, cum = 0, t = 0.0
print("t,shift,cum")
while t < dur - 0.05 {
  if let (img, _) = try? await gen.image(at: CMTime(seconds: t, preferredTimescale: 600)) {
    let p = profile(img)
    if let q = prev { let s = bestShift(q, p); cum += s; print(String(format: "%.2f,%d,%d", t, s, cum)) }
    prev = p
  }
  t += step
}
