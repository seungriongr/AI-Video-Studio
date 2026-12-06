// Motion preview of a CapCut draft (read-only): renders the timeline to a small MP4 so that rhythm, motion and
// sound can be watched and compared (old vs new). This is an APPROXIMATION, not CapCut's renderer:
// footage (with speed), designed graphic layers (incl. frame-by-frame motion), texts with the real font file and
// the calibrated size model, sticker preview images, voice/music/footage audio at their volumes.
// NOT simulated: 花字 looks, CapCut text/sticker animations, transitions, filters. Say so wherever it is shown.
// usage: preview_render <job.json>
// job: {"canvas":[1080,1920],"k":6.3,"fps":15,"width":540,"duration":s,"out":"x.mp4","label":"A",
//       "shots":[{"t0","dur","src","s0","speed","volume"}], "overlays":[{"t0","t1","kind","x","y","scale","rot",…}],
//       "audio":[{"path","t0","s0","dur","speed","volume"}]}
import AppKit
import AVFoundation
import CoreText
import Foundation

let job = try JSONSerialization.jsonObject(with: Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1]))) as! [String: Any]
let canvas = job["canvas"] as! [Double]
let K = job["k"] as? Double ?? 6.3
let FPS = job["fps"] as? Double ?? 15
let RW = (job["width"] as? Double ?? 540).rounded(), RH = (RW * canvas[1] / canvas[0] / 2).rounded() * 2
let R = RW / canvas[0]
let DUR = job["duration"] as! Double
let out = job["out"] as! String
let label = job["label"] as? String ?? ""
let shots = job["shots"] as! [[String: Any]]
let overlays = job["overlays"] as? [[String: Any]] ?? []
let audio = job["audio"] as? [[String: Any]] ?? []
func d(_ o: [String: Any], _ k: String, _ v: Double = 0) -> Double { o[k] as? Double ?? (o[k] as? Int).map(Double.init) ?? v }

var gens: [String: AVAssetImageGenerator] = [:]
func frame(_ src: String, _ t: Double) async -> CGImage? {
  if gens[src] == nil {
    let g = AVAssetImageGenerator(asset: AVURLAsset(url: URL(fileURLWithPath: src)))
    g.appliesPreferredTrackTransform = true
    let tol = CMTime(seconds: 0.5 / FPS, preferredTimescale: 600)
    g.requestedTimeToleranceBefore = tol; g.requestedTimeToleranceAfter = tol
    g.maximumSize = CGSize(width: RW * 1.5, height: RH * 1.5); gens[src] = g
  }
  return try? await gens[src]!.image(at: CMTime(seconds: max(0, t), preferredTimescale: 600)).image
}
var imgs: [String: CGImage] = [:]
func image(_ p: String) -> CGImage? {
  if let c = imgs[p] { return c }
  guard let im = NSImage(contentsOfFile: p), let cg = im.cgImage(forProposedRect: nil, context: nil, hints: nil) else { return nil }
  imgs[p] = cg; return cg
}
var fonts: [String: CTFont] = [:]
func font(_ path: String?, _ size: Double) -> CTFont {
  if let p = path, FileManager.default.fileExists(atPath: p) {
    if fonts[p] == nil, let fd = (CTFontManagerCreateFontDescriptorsFromURL(URL(fileURLWithPath: p) as CFURL) as? [CTFontDescriptor])?.first {
      fonts[p] = CTFontCreateWithFontDescriptor(fd, 12, nil)
    }
    if let f = fonts[p] { return CTFontCreateCopyWithAttributes(f, size, nil, nil) }
  }
  return CTFontCreateWithName("PingFangTC-Semibold" as CFString, size, nil)
}
func color(_ h: String?) -> NSColor {
  guard let h = h, h.count == 7, let v = Int(h.dropFirst(), radix: 16) else { return .white }
  return NSColor(red: CGFloat((v >> 16) & 255) / 255, green: CGFloat((v >> 8) & 255) / 255, blue: CGFloat(v & 255) / 255, alpha: 1)
}
func drawText(_ ctx: CGContext, _ o: [String: Any], _ sc: Double) {
  let size = d(o, "size", 15) * K * sc * R
  let f0 = font(o["font"] as? String, size)
  let maxW = d(o, "maxw", 0.82) * RW
  func w(_ t: String) -> Double { CTLineGetTypographicBounds(CTLineCreateWithAttributedString(NSAttributedString(string: t, attributes: [.font: f0])), nil, nil, nil) }
  var lines: [String] = []
  for raw in (o["text"] as? String ?? "").components(separatedBy: "\n") {       // same wrapping model as qa_render
    var cur = ""
    for tok in raw.map({ String($0) }) {
      if w(cur + tok) > maxW && !cur.isEmpty {
        if tok != " ", let sp = cur.lastIndex(of: " "), cur.unicodeScalars.last.map({ $0.isASCII }) == true {
          lines.append(String(cur[..<sp])); cur = String(cur[cur.index(after: sp)...]) + tok
        } else { lines.append(cur); cur = tok == " " ? "" : tok }
      } else { cur += tok }
    }
    lines.append(cur)
  }
  let lh = size * 1.25
  let fill = color(o["color"] as? String)
  // dark fill -> light outline, light fill -> dark outline (CapCut default subtitle look is a dark stroke)
  var bri: CGFloat = 1; fill.usingColorSpace(.deviceRGB)?.getHue(nil, saturation: nil, brightness: &bri, alpha: nil)
  for (i, ln) in lines.enumerated() {
    for (stroke, sw) in [(bri < 0.35 ? NSColor.white : NSColor.black, 4.0), (fill, 0.0)] {
      let attr = NSAttributedString(string: ln, attributes: sw > 0 ? [.font: f0, .strokeColor: stroke, .strokeWidth: sw] : [.font: f0, .foregroundColor: fill])
      let line = CTLineCreateWithAttributedString(attr)
      let lw = CTLineGetTypographicBounds(line, nil, nil, nil)
      ctx.textPosition = CGPoint(x: -lw / 2, y: (Double(lines.count) / 2 - Double(i) - 0.8) * lh)
      CTLineDraw(line, ctx)
    }
  }
}

// ---- video ----
let tmpV = out + ".video.mp4"
try? FileManager.default.removeItem(atPath: tmpV)
let writer = try AVAssetWriter(outputURL: URL(fileURLWithPath: tmpV), fileType: .mp4)
let vin = AVAssetWriterInput(mediaType: .video, outputSettings: [AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: Int(RW), AVVideoHeightKey: Int(RH),
  AVVideoCompressionPropertiesKey: [AVVideoAverageBitRateKey: 3_000_000]])
let adaptor = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: vin, sourcePixelBufferAttributes: [
  kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32ARGB, kCVPixelBufferWidthKey as String: Int(RW), kCVPixelBufferHeightKey as String: Int(RH)])
writer.add(vin); writer.startWriting(); writer.startSession(atSourceTime: .zero)
let n = Int((DUR * FPS).rounded(.up))
let sorted = shots.sorted { d($0, "t0") < d($1, "t0") }
for i in 0..<n {
  let t = Double(i) / FPS
  var pb: CVPixelBuffer?
  CVPixelBufferPoolCreatePixelBuffer(nil, adaptor.pixelBufferPool!, &pb)
  guard let buf = pb else { break }
  CVPixelBufferLockBaseAddress(buf, [])
  let ctx = CGContext(data: CVPixelBufferGetBaseAddress(buf), width: Int(RW), height: Int(RH), bitsPerComponent: 8,
                      bytesPerRow: CVPixelBufferGetBytesPerRow(buf), space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedFirst.rawValue)!
  ctx.setFillColor(CGColor(gray: 0, alpha: 1)); ctx.fill(CGRect(x: 0, y: 0, width: RW, height: RH))
  let sh = sorted.last(where: { d($0, "t0") <= t + 1e-6 }) ?? sorted[0]
  let st = d(sh, "s0") + min(t - d(sh, "t0"), d(sh, "dur") - 0.02) * d(sh, "speed", 1)
  if let img = await frame(sh["src"] as! String, st) {
    let iw = Double(img.width), ih = Double(img.height)
    let s = max(RW / iw, RH / ih) * d(sh, "scale", 1)
    ctx.draw(img, in: CGRect(x: (RW - iw * s) / 2, y: (RH - ih * s) / 2, width: iw * s, height: ih * s))
  }
  for o in overlays where d(o, "t0") <= t && t < d(o, "t1") {        // track order = draw order (as built)
    let kind = o["kind"] as? String ?? ""
    if kind == "image" { if let p = o["img"] as? String, let cg = image(p) { ctx.draw(cg, in: CGRect(x: 0, y: 0, width: RW, height: RH)) }; continue }
    let sc = d(o, "scale", 1), rot = d(o, "rot") * .pi / 180
    ctx.saveGState(); ctx.translateBy(x: RW / 2 * (1 + d(o, "x")), y: RH / 2 * (1 + d(o, "y"))); ctx.rotate(by: -rot)
    if kind == "text" { drawText(ctx, o, sc) }
    else if let p = o["img"] as? String, let cg = image(p) {
      let side = 300.0 * sc * R, ar = Double(cg.width) / Double(cg.height)
      let bw = ar >= 1 ? side : side * ar, bh = ar >= 1 ? side / ar : side
      ctx.draw(cg, in: CGRect(x: -bw / 2, y: -bh / 2, width: bw, height: bh))
    }
    ctx.restoreGState()
  }
  if !label.isEmpty {
    let lab = NSAttributedString(string: " \(label) · preview, not CapCut render ", attributes: [.font: CTFontCreateWithName("Menlo" as CFString, 11, nil),
      .foregroundColor: NSColor(white: 1, alpha: 0.85), .backgroundColor: NSColor(white: 0, alpha: 0.45)])
    ctx.textPosition = CGPoint(x: 4, y: 6); CTLineDraw(CTLineCreateWithAttributedString(lab), ctx)
  }
  CVPixelBufferUnlockBaseAddress(buf, [])
  while !vin.isReadyForMoreMediaData { try await Task.sleep(nanoseconds: 2_000_000) }
  adaptor.append(buf, withPresentationTime: CMTime(value: CMTimeValue(i), timescale: CMTimeScale(FPS)))
}
vin.markAsFinished()
await writer.finishWriting()
if writer.status != .completed { FileHandle.standardError.write("video write failed: \(String(describing: writer.error))\n".data(using: .utf8)!); exit(1) }

// ---- mux: rendered picture + voice/music + footage sound (speed-scaled), each at its timeline volume ----
let comp = AVMutableComposition()
let vAsset = AVURLAsset(url: URL(fileURLWithPath: tmpV))
let vTrack = try await vAsset.loadTracks(withMediaType: .video).first!
let cv = comp.addMutableTrack(withMediaType: .video, preferredTrackID: kCMPersistentTrackID_Invalid)!
try cv.insertTimeRange(CMTimeRange(start: .zero, duration: try await vAsset.load(.duration)), of: vTrack, at: .zero)
var params: [AVMutableAudioMixInputParameters] = []
func cm(_ s: Double) -> CMTime { CMTime(seconds: s, preferredTimescale: 48000) }
var sources: [[String: Any]] = audio
for sh in sorted where d(sh, "volume", 0) > 0.001 {
  sources.append(["path": sh["src"]!, "t0": d(sh, "t0"), "s0": d(sh, "s0"), "dur": d(sh, "dur"), "speed": d(sh, "speed", 1), "volume": d(sh, "volume")])
}
// one composition track per source file (segments of one file never overlap on the timeline): dozens of tracks,
// one per segment, made AVAssetExportSession stall. Volume is set per segment start.
var byPath: [String: [[String: Any]]] = [:]
for a in sources { byPath[a["path"] as! String, default: []].append(a) }
for (path, segs) in byPath {
  let asset = AVURLAsset(url: URL(fileURLWithPath: path))
  guard let at = try? await asset.loadTracks(withMediaType: .audio).first else { continue }
  let ct = comp.addMutableTrack(withMediaType: .audio, preferredTrackID: kCMPersistentTrackID_Invalid)!
  let p = AVMutableAudioMixInputParameters(track: ct)
  var ok = false
  for a in segs.sorted(by: { d($0, "t0") < d($1, "t0") }) {
    let sp = d(a, "speed", 1), dur = d(a, "dur"), t0 = d(a, "t0")
    do {
      try ct.insertTimeRange(CMTimeRange(start: cm(d(a, "s0")), duration: cm(dur * sp)), of: at, at: cm(t0))
      if abs(sp - 1) > 0.01 { ct.scaleTimeRange(CMTimeRange(start: cm(t0), duration: cm(dur * sp)), toDuration: cm(dur)) }
      p.setVolume(Float(d(a, "volume", 1)), at: cm(t0)); ok = true
    } catch { continue }
  }
  if ok { params.append(p) }
}
let mix = AVMutableAudioMix(); mix.inputParameters = params
try? FileManager.default.removeItem(atPath: out)
let ex = AVAssetExportSession(asset: comp, presetName: AVAssetExportPresetHighestQuality)!
ex.audioMix = mix; ex.outputURL = URL(fileURLWithPath: out); ex.outputFileType = .mp4
ex.timeRange = CMTimeRange(start: .zero, duration: cm(DUR))
// watchdog: an AVAssetExportSession can stall; never hang a pipeline on it
let watchdog = Task { try? await Task.sleep(nanoseconds: 240_000_000_000); ex.cancelExport() }
await ex.export()
watchdog.cancel()
if ex.status != .completed {
  FileHandle.standardError.write("mux failed (\(ex.status.rawValue)): \(String(describing: ex.error)) — picture kept at \(tmpV)\n".data(using: .utf8)!)
  exit(1)
}
try? FileManager.default.removeItem(atPath: tmpV)
print("preview \(String(format: "%.1f", DUR)) s, \(n) frames @ \(Int(FPS)) fps, \(sources.count) sound source(s) -> \(out)")
