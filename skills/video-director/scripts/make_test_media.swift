// Synthetic test footage (no private media needed): a 1080x1920 H.264 clip with a moving street-like scene —
// sky band, a "road" with lane marks scrolling (forward motion), a block "sign" with text drifting sideways
// (a camera turn), a timecode. Used by tests/e2e.sh and CI.
// usage: make_test_media <out.mp4> [seconds=24]
import AVFoundation
import AppKit
import CoreGraphics
import CoreText

let a = CommandLine.arguments
let url = URL(fileURLWithPath: a[1]); let secs = Double(a.count > 2 ? a[2] : "24") ?? 24
try? FileManager.default.removeItem(at: url)
let W = 1080, H = 1920, fps: Int32 = 30
let w = try AVAssetWriter(outputURL: url, fileType: .mp4)
let inp = AVAssetWriterInput(mediaType: .video, outputSettings: [AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: W, AVVideoHeightKey: H])
let ad = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: inp, sourcePixelBufferAttributes: [
  kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32ARGB, kCVPixelBufferWidthKey as String: W, kCVPixelBufferHeightKey as String: H])
w.add(inp); w.startWriting(); w.startSession(atSourceTime: .zero)
let n = Int(secs * Double(fps))
func text(_ c: CGContext, _ s: String, _ x: CGFloat, _ y: CGFloat, _ size: CGFloat, _ col: NSColor) {
  let line = CTLineCreateWithAttributedString(NSAttributedString(string: s, attributes: [.font: NSFont.boldSystemFont(ofSize: size), .foregroundColor: col]))
  c.textPosition = CGPoint(x: x, y: y); CTLineDraw(line, c)
}
for i in 0..<n {
  while !inp.isReadyForMoreMediaData { usleep(2000) }
  var pb: CVPixelBuffer?
  CVPixelBufferPoolCreatePixelBuffer(nil, ad.pixelBufferPool!, &pb)
  CVPixelBufferLockBaseAddress(pb!, [])
  let c = CGContext(data: CVPixelBufferGetBaseAddress(pb!), width: W, height: H, bitsPerComponent: 8, bytesPerRow: CVPixelBufferGetBytesPerRow(pb!),
                    space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.noneSkipFirst.rawValue)!
  let t = Double(i) / Double(fps)
  let turn = CGFloat(max(0, min(1, (t - secs * 0.5) / 2.0)))           // a 2 s "left turn" in the middle
  c.setFillColor(NSColor(calibratedRed: 0.55, green: 0.70, blue: 0.86, alpha: 1).cgColor); c.fill(CGRect(x: 0, y: 1100, width: W, height: 820))
  c.setFillColor(NSColor(calibratedRed: 0.42, green: 0.42, blue: 0.45, alpha: 1).cgColor); c.fill(CGRect(x: 0, y: 0, width: W, height: 1100))
  for k in 0..<8 {                                                       // buildings drift right when turning left
    let x = CGFloat((k * 170 + Int(turn * 900)) % 1400) - 160
    c.setFillColor(NSColor(calibratedWhite: 0.25 + 0.06 * CGFloat(k % 3), alpha: 1).cgColor)
    c.fill(CGRect(x: x, y: 1100, width: 140, height: CGFloat(260 + (k * 97) % 420)))
  }
  let off = CGFloat((i * 18) % 240)                                      // lane marks scroll = walking forward
  c.setFillColor(NSColor.white.cgColor)
  for k in 0..<6 { c.fill(CGRect(x: 520, y: 1100 - CGFloat(k) * 240 + off - 240, width: 40, height: 120)) }
  c.setFillColor(NSColor(calibratedRed: 0.9, green: 0.3, blue: 0.2, alpha: 1).cgColor)
  let sx = 120 + turn * 600
  c.fill(CGRect(x: sx, y: 1250, width: 420, height: 130))
  text(c, "SAMPLE SHOP", sx + 30, 1300, 56, .white)
  text(c, String(format: "%05.2f", t), 40, 60, 48, .white)
  CVPixelBufferUnlockBaseAddress(pb!, [])
  ad.append(pb!, withPresentationTime: CMTime(value: CMTimeValue(i), timescale: fps))
}
inp.markAsFinished()
let sem = DispatchSemaphore(value: 0)
w.finishWriting { sem.signal() }
sem.wait()
print(w.status == .completed ? "test media -> \(a[1]) (\(secs) s)" : "failed: \(w.error?.localizedDescription ?? "?")")
