// Read-only measurement pass over a reference video. Samples every <step> s:
//  - frame difference (cut detection), brightness, saturation, 5 dominant colours
//  - on-screen text via Vision OCR (string, box, height) -> caption hierarchy, timing, position
//  - audio RMS envelope (music/voice presence, loudness rhythm)
// usage: ref_scan <video> <step> > scan.json
import AVFoundation
import CoreGraphics
import Foundation
import Vision

let a = CommandLine.arguments
let url = URL(fileURLWithPath: a[1]); let step = Double(a[2]) ?? 0.25
let asset = AVURLAsset(url: url)
let dur = try await asset.load(.duration).seconds
let gen = AVAssetImageGenerator(asset: asset)
gen.appliesPreferredTrackTransform = true
gen.requestedTimeToleranceBefore = .zero; gen.requestedTimeToleranceAfter = .zero
gen.maximumSize = CGSize(width: 540, height: 960)

func pixels(_ img: CGImage, _ w: Int, _ h: Int) -> [UInt8] {
  var buf = [UInt8](repeating: 0, count: w * h * 4)
  let c = CGContext(data: &buf, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4,
                    space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
  c.draw(img, in: CGRect(x: 0, y: 0, width: w, height: h)); return buf
}
var samples: [[String: Any]] = []
var prev: [UInt8]? = nil
var t = 0.0
while t < dur - 0.02 {
  guard let (img, _) = try? await gen.image(at: CMTime(seconds: t, preferredTimescale: 600)) else { t += step; continue }
  let w = 48, h = 85, px = pixels(img, w, h)
  var diff = 0.0, bri = 0.0, sat = 0.0
  var hist = [Int: Int]()
  for i in stride(from: 0, to: px.count, by: 4) {
    let r = Double(px[i]), g = Double(px[i + 1]), b = Double(px[i + 2])
    let mx = max(r, g, b), mn = min(r, g, b)
    bri += mx / 255; sat += mx > 0 ? (mx - mn) / mx : 0
    hist[(Int(r) >> 5) << 6 | (Int(g) >> 5) << 3 | (Int(b) >> 5), default: 0] += 1
    if let p = prev { diff += abs(r - Double(p[i])) + abs(g - Double(p[i + 1])) + abs(b - Double(p[i + 2])) }
  }
  let n = Double(w * h)
  let top = hist.sorted { $0.value > $1.value }.prefix(5).map { k, v -> String in
    String(format: "#%02X%02X%02X:%.0f%%", ((k >> 6) & 7) * 32 + 16, ((k >> 3) & 7) * 32 + 16, (k & 7) * 32 + 16, Double(v) / n * 100) }
  prev = px
  let req = VNRecognizeTextRequest(); req.recognitionLevel = .accurate; req.usesLanguageCorrection = false
  req.recognitionLanguages = ["zh-Hant", "ja-JP", "en-US", "ko-KR"]
  try? VNImageRequestHandler(cgImage: img).perform([req])
  var texts: [[String: Any]] = []
  for o in req.results ?? [] {
    guard let c = o.topCandidates(1).first, c.confidence > 0.3 else { continue }
    let b = o.boundingBox
    texts.append(["s": c.string, "x": (b.midX * 1000).rounded() / 1000, "y": ((1 - b.midY) * 1000).rounded() / 1000,
                  "h": (b.height * 1000).rounded() / 1000, "w": (b.width * 1000).rounded() / 1000])
  }
  samples.append(["t": (t * 100).rounded() / 100, "diff": diff / n / 3, "bri": bri / n, "sat": sat / n, "colors": top, "texts": texts])
  t += step
}
// audio envelope
var env: [Double] = []
if let at = try? await asset.loadTracks(withMediaType: .audio).first, let rd = try? AVAssetReader(asset: asset) {
  let out = AVAssetReaderTrackOutput(track: at, outputSettings: [AVFormatIDKey: kAudioFormatLinearPCM, AVLinearPCMBitDepthKey: 16,
    AVLinearPCMIsFloatKey: false, AVLinearPCMIsNonInterleaved: false, AVSampleRateKey: 16000, AVNumberOfChannelsKey: 1])
  rd.add(out); rd.startReading()
  var acc = 0.0, cnt = 0; let per = Int(16000 * step)
  while let sb = out.copyNextSampleBuffer(), let bb = CMSampleBufferGetDataBuffer(sb) {
    let len = CMBlockBufferGetDataLength(bb)        // copy: block buffers can be non-contiguous
    var s = [Int16](repeating: 0, count: len / 2)
    _ = s.withUnsafeMutableBytes { CMBlockBufferCopyDataBytes(bb, atOffset: 0, dataLength: len / 2 * 2, destination: $0.baseAddress!) }
    for i in 0..<(len / 2) { let v = Double(s[i]) / 32768; acc += v * v; cnt += 1
      if cnt == per { env.append((sqrt(acc / Double(cnt)) * 1000).rounded() / 1000); acc = 0; cnt = 0 } }
  }
}
let res: [String: Any] = ["path": a[1], "duration": dur, "step": step, "samples": samples, "audio_rms": env]
FileHandle.standardOutput.write(try JSONSerialization.data(withJSONObject: res))
