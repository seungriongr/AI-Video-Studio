// Read-only storyboard renderer for visual QA of a CapCut draft (approximation, NOT CapCut's renderer).
// Draws the real source frame (cover-scaled to the canvas) + text boxes (real font file, stroke, colour)
// + sticker preview images from the CapCut cache (with rotation), then reports text bounding boxes and
// frame-difference scores. Text effects (花字) are NOT simulated — only position/size/wrapping.
// usage: qa_render <job.json> <out_dir>
// job: {"canvas":[1080,1920],"k":4.0,"frames":[{"label","src","srcTime","overlays":[...]}],
//       "compare":[{"name","a":{"src","srcTime"},"b":{"src","srcTime"}}]}
import AppKit
import AVFoundation
import CoreText
import Foundation
import Vision

let args = CommandLine.arguments
let job = try JSONSerialization.jsonObject(with: Data(contentsOf: URL(fileURLWithPath: args[1]))) as! [String: Any]
let outDir = args[2]
try? FileManager.default.createDirectory(atPath: outDir, withIntermediateDirectories: true)
let canvas = job["canvas"] as! [Double]
let CW = canvas[0], CH = canvas[1]
let K = job["k"] as? Double ?? 4.0          // px per font-size unit at scale 1 (calibrated, see qa.py)
let RW = 540.0, RH = RW * CH / CW            // render size (half of 1080x1920)
let R = RW / CW

var gens: [String: AVAssetImageGenerator] = [:]
func frame(_ src: String, _ t: Double, _ maxW: Double) async -> CGImage? {
  let key = src + "|\(maxW)"
  if gens[key] == nil {
    let g = AVAssetImageGenerator(asset: AVURLAsset(url: URL(fileURLWithPath: src)))
    g.appliesPreferredTrackTransform = true
    g.requestedTimeToleranceBefore = .zero; g.requestedTimeToleranceAfter = .zero
    g.maximumSize = CGSize(width: maxW, height: maxW * 4); gens[key] = g
  }
  return try? await gens[key]!.image(at: CMTime(seconds: t, preferredTimescale: 600)).image
}
var fonts: [String: CTFont] = [:]
func font(_ path: String?, _ size: Double) -> CTFont {
  if let p = path, FileManager.default.fileExists(atPath: p) {
    if fonts[p] == nil, let d = (CTFontManagerCreateFontDescriptorsFromURL(URL(fileURLWithPath: p) as CFURL) as? [CTFontDescriptor])?.first {
      fonts[p] = CTFontCreateWithFontDescriptor(d, 12, nil)
    }
    if let f = fonts[p] { return CTFontCreateCopyWithAttributes(f, size, nil, nil) }
  }
  return CTFontCreateWithName("PingFangTC-Semibold" as CFString, size, nil)
}
func color(_ h: String?) -> CGColor {
  guard let h = h, h.count == 7, let v = Int(h.dropFirst(), radix: 16) else { return CGColor(red: 1, green: 1, blue: 1, alpha: 1) }
  return CGColor(red: CGFloat((v >> 16) & 255) / 255, green: CGFloat((v >> 8) & 255) / 255, blue: CGFloat(v & 255) / 255, alpha: 1)
}
func gray(_ img: CGImage, _ w: Int = 64, _ h: Int = 114) -> [Double] {
  var buf = [UInt8](repeating: 0, count: w * h)
  let c = CGContext(data: &buf, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w, space: CGColorSpaceCreateDeviceGray(), bitmapInfo: 0)!
  c.draw(img, in: CGRect(x: 0, y: 0, width: w, height: h)); return buf.map { Double($0) }
}

var report: [String: Any] = ["frames": [], "compare": []]
var tiles: [(String, CGImage)] = []
for f in job["frames"] as! [[String: Any]] {
  let label = f["label"] as! String
  let ctx = CGContext(data: nil, width: Int(RW), height: Int(RH), bitsPerComponent: 8, bytesPerRow: 0,
                      space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
  ctx.setFillColor(CGColor(gray: 0, alpha: 1)); ctx.fill(CGRect(x: 0, y: 0, width: RW, height: RH))
  if let img = await frame(f["src"] as! String, f["srcTime"] as! Double, 720) {
    let iw = Double(img.width), ih = Double(img.height)
    let s = max(RW / iw, RH / ih) * (f["videoScaleExtra"] as? Double ?? 1.0)   // cover
    ctx.draw(img, in: CGRect(x: (RW - iw * s) / 2, y: (RH - ih * s) / 2, width: iw * s, height: ih * s))
  }
  // designed graphic layers are part of the picture: draw them BEFORE analysing signs/faces/attention
  for o in f["overlays"] as? [[String: Any]] ?? [] where (o["kind"] as? String) == "image" {
    if let p = o["img"] as? String, let im = NSImage(contentsOfFile: p), let cg = im.cgImage(forProposedRect: nil, context: nil, hints: nil) {
      ctx.draw(cg, in: CGRect(x: 0, y: 0, width: RW, height: RH)) }
  }
  // sign/text regions in the footage itself (Vision OCR on the composed video frame, before overlays)
  var signs: [[String: Any]] = []
  if let base = ctx.makeImage() {
    let req = VNRecognizeTextRequest(); req.recognitionLevel = .accurate; req.usesLanguageCorrection = false   // .fast missed angled shop signs
    req.recognitionLanguages = ["en-US", "zh-Hant", "ja-JP", "ko-KR"]
    try? VNImageRequestHandler(cgImage: base).perform([req])
    for o in req.results ?? [] {
      let b = o.boundingBox
      if b.height < 0.012 { continue }
      signs.append(["text": o.topCandidates(1).first?.string ?? "", "x0": b.minX, "x1": b.maxX, "y0": 1 - b.maxY, "y1": 1 - b.minY])
    }
  }
  // composition: faces (never cover) + attention saliency (where the eye goes first) on the same composed frame
  var faces: [[String: Any]] = [], salient: [[String: Any]] = [], heat: [[Double]] = [], detail: [[Double]] = []
  if let base = ctx.makeImage() {
    let fq = VNDetectFaceRectanglesRequest(), sq = VNGenerateAttentionBasedSaliencyImageRequest()
    try? VNImageRequestHandler(cgImage: base).perform([fq, sq])
    for o in fq.results ?? [] where o.boundingBox.height > 0.025 {
      let b = o.boundingBox; faces.append(["x0": Double(b.minX), "x1": Double(b.maxX), "y0": Double(1 - b.maxY), "y1": Double(1 - b.minY)])
    }
    // attention heat grid 16 rows x 8 cols (row 0 = top), normalised 0..1: where the eye goes; text belongs in calm cells
    if let pb = sq.results?.first?.pixelBuffer {
      CVPixelBufferLockBaseAddress(pb, .readOnly)
      let w = CVPixelBufferGetWidth(pb), h = CVPixelBufferGetHeight(pb), rb = CVPixelBufferGetBytesPerRow(pb)
      if let base = CVPixelBufferGetBaseAddress(pb) {
        var g = Array(repeating: Array(repeating: 0.0, count: 8), count: 16), n = Array(repeating: Array(repeating: 0.0, count: 8), count: 16)
        for yy in 0..<h { let row = base.advanced(by: yy * rb).assumingMemoryBound(to: Float32.self)
          for xx in 0..<w { let r = min(15, yy * 16 / h), c = min(7, xx * 8 / w); g[r][c] += Double(row[xx]); n[r][c] += 1 } }
        var mx = 1e-9; for r in 0..<16 { for c in 0..<8 { g[r][c] /= max(n[r][c], 1); mx = max(mx, g[r][c]) } }
        heat = g.map { $0.map { ($0 / mx * 100).rounded() / 100 } }
      }
      CVPixelBufferUnlockBaseAddress(pb, .readOnly)
    }
    // detail grid 16x8 (row 0 = top): mean edge strength 0..1 of the composed picture (footage + graphics).
    // low detail + low attention + no overlay = empty space (space.py decides if it is natural or dead space)
    do {
      let gw = 108, gh = 192
      var px = [UInt8](repeating: 0, count: gw * gh)
      let gctx = CGContext(data: &px, width: gw, height: gh, bitsPerComponent: 8, bytesPerRow: gw, space: CGColorSpaceCreateDeviceGray(),
                           bitmapInfo: CGImageAlphaInfo.none.rawValue)!
      gctx.draw(base, in: CGRect(x: 0, y: 0, width: gw, height: gh))
      var g = Array(repeating: Array(repeating: 0.0, count: 8), count: 16), n = Array(repeating: Array(repeating: 0.0, count: 8), count: 16)
      for yy in 1..<(gh - 1) { for xx in 1..<(gw - 1) {
        let i = yy * gw + xx
        let gx = Double(px[i + 1]) - Double(px[i - 1]), gy = Double(px[i + gw]) - Double(px[i - gw])
        let r = min(15, yy * 16 / gh), c = min(7, xx * 8 / gw)       // bitmap row 0 = top for gray contexts read this way
        g[r][c] += min(1.0, sqrt(gx * gx + gy * gy) / 120.0); n[r][c] += 1 } }
      detail = g.enumerated().map { (r, row) in row.enumerated().map { (c, v) in (v / max(n[r][c], 1) * 100).rounded() / 100 } }
    }
    for o in (sq.results?.first?.salientObjects ?? []) {
      let b = o.boundingBox; salient.append(["x0": Double(b.minX), "x1": Double(b.maxX), "y0": Double(1 - b.maxY), "y1": Double(1 - b.minY), "conf": Double(o.confidence)])
    }
    ctx.setLineWidth(1.5)
    ctx.setStrokeColor(CGColor(red: 0.2, green: 1, blue: 0.3, alpha: 0.8))        // faces: green
    for f0 in faces { let x0 = f0["x0"] as! Double, x1 = f0["x1"] as! Double, y0 = f0["y0"] as! Double, y1 = f0["y1"] as! Double
      ctx.stroke(CGRect(x: x0 * RW, y: (1 - y1) * RH, width: (x1 - x0) * RW, height: (y1 - y0) * RH)) }
    ctx.setStrokeColor(CGColor(red: 0.3, green: 0.7, blue: 1, alpha: 0.6)); ctx.setLineDash(phase: 0, lengths: [2, 4])   // focus: blue dotted
    for s0 in salient { let x0 = s0["x0"] as! Double, x1 = s0["x1"] as! Double, y0 = s0["y0"] as! Double, y1 = s0["y1"] as! Double
      ctx.stroke(CGRect(x: x0 * RW, y: (1 - y1) * RH, width: (x1 - x0) * RW, height: (y1 - y0) * RH)) }
    ctx.setLineDash(phase: 0, lengths: [])
  }
  var boxes: [[String: Any]] = []
  for o in f["overlays"] as? [[String: Any]] ?? [] {
    let x = o["x"] as? Double ?? 0, y = o["y"] as? Double ?? 0, sc = o["scale"] as? Double ?? 1
    let rot = (o["rot"] as? Double ?? 0) * .pi / 180
    let cx = RW / 2 * (1 + x), cy = RH / 2 * (1 + y)          // CG origin bottom-left, y up = CapCut y up
    ctx.saveGState(); ctx.translateBy(x: cx, y: cy); ctx.rotate(by: -rot)   // CapCut rotation is clockwise
    var bw = 0.0, bh = 0.0
    if (o["kind"] as? String) == "image" {          // already drawn under the analysis above
      bw = RW; bh = RH
    } else if (o["kind"] as? String) == "text" {
      let size = (o["size"] as? Double ?? 15) * K * sc * R
      let f0 = font(o["font"] as? String, size)
      // CapCut wraps a line wider than line_max_width (fraction of canvas width): CJK per char, Latin per word
      let maxW = (o["maxw"] as? Double ?? 0.82) * RW
      func w(_ t: String) -> Double { CTLineGetTypographicBounds(CTLineCreateWithAttributedString(NSAttributedString(string: t, attributes: [.font: f0])), nil, nil, nil) }
      var lines: [String] = []
      for raw in (o["text"] as? String ?? "").components(separatedBy: "\n") {
        var cur = ""
        for tok in raw.split(omittingEmptySubsequences: false, whereSeparator: { _ in false }).joined().map({ String($0) }) {
          if w(cur + tok) > maxW && !cur.isEmpty {
            if tok != " ", let sp = cur.lastIndex(of: " "), cur.unicodeScalars.last.map({ $0.isASCII }) == true {
              lines.append(String(cur[..<sp])); cur = String(cur[cur.index(after: sp)...]) + tok
            } else { lines.append(cur); cur = tok == " " ? "" : tok }
          } else { cur += tok }
        }
        lines.append(cur)
      }
      let lh = size * 1.25
      var ws: [Double] = []
      for (i, ln) in lines.enumerated() {
        let attr = NSAttributedString(string: ln, attributes: [.font: f0, .foregroundColor: NSColor(cgColor: color(o["color"] as? String))!,
          .strokeColor: NSColor.black, .strokeWidth: -3.0])
        let line = CTLineCreateWithAttributedString(attr)
        let w = CTLineGetTypographicBounds(line, nil, nil, nil); ws.append(w)
        ctx.textPosition = CGPoint(x: -w / 2, y: (Double(lines.count) / 2 - Double(i) - 0.8) * lh)
        CTLineDraw(line, ctx)
      }
      bw = (ws.max() ?? 0); bh = lh * Double(lines.count)
      if let fx = o["fx"] as? String, !fx.isEmpty {   // mark that a 花字 is applied but not simulated
        ctx.setStrokeColor(CGColor(red: 1, green: 0.2, blue: 0.8, alpha: 0.9)); ctx.setLineWidth(1)
        ctx.setLineDash(phase: 0, lengths: [4, 3]); ctx.stroke(CGRect(x: -bw / 2 - 3, y: -bh / 2 - 3, width: bw + 6, height: bh + 6))
        ctx.setLineDash(phase: 0, lengths: [])
      }
    } else {
      let side = 300.0 * sc * R                      // sticker drawn ~300 px at scale 1 (approximation)
      if let p = o["img"] as? String, let im = NSImage(contentsOfFile: p), let cg = im.cgImage(forProposedRect: nil, context: nil, hints: nil) {
        let ar = Double(cg.width) / Double(cg.height)
        bw = ar >= 1 ? side : side * ar; bh = ar >= 1 ? side / ar : side
        ctx.draw(cg, in: CGRect(x: -bw / 2, y: -bh / 2, width: bw, height: bh))
      } else {
        bw = side; bh = side
        ctx.setStrokeColor(CGColor(red: 0, green: 1, blue: 1, alpha: 1)); ctx.setLineWidth(2)
        ctx.stroke(CGRect(x: -bw / 2, y: -bh / 2, width: bw, height: bh))
      }
    }
    ctx.restoreGState()
    // axis-aligned bbox in canvas units (0..1, origin top-left) of the rotated box
    let c = abs(cos(rot)), s = abs(sin(rot))
    let ew = (bw * c + bh * s) / RW, eh = (bw * s + bh * c) / RH
    let ncx = cx / RW, ncy = 1 - cy / RH
    boxes.append(["id": o["id"] ?? "", "kind": o["kind"] ?? "", "x0": ncx - ew / 2, "x1": ncx + ew / 2, "y0": ncy - eh / 2, "y1": ncy + eh / 2])
  }
  // label
  let lab = NSAttributedString(string: label, attributes: [.font: CTFontCreateWithName("Menlo-Bold" as CFString, 15, nil),
    .foregroundColor: NSColor.yellow, .backgroundColor: NSColor(white: 0, alpha: 0.6)])
  ctx.textPosition = CGPoint(x: 6, y: RH - 20); CTLineDraw(CTLineCreateWithAttributedString(lab), ctx)
  // Instagram Reels UI zones (approx): bottom 20 %, right column 12 % in the lower half
  ctx.setStrokeColor(CGColor(red: 1, green: 0, blue: 0, alpha: 0.5)); ctx.setLineWidth(1)
  ctx.stroke(CGRect(x: 0, y: 0, width: RW, height: RH * 0.2)); ctx.stroke(CGRect(x: RW * 0.88, y: RH * 0.2, width: RW * 0.12, height: RH * 0.3))
  let img = ctx.makeImage()!
  tiles.append((label, img))
  var fr = f; fr["boxes"] = boxes; fr["signs"] = signs; fr["faces"] = faces; fr["salient"] = salient; fr["heat"] = heat; fr["detail"] = detail; fr.removeValue(forKey: "overlays")
  var arr = report["frames"] as! [[String: Any]]; arr.append(fr); report["frames"] = arr
}
for c in job["compare"] as? [[String: Any]] ?? [] {
  let a = c["a"] as! [String: Any], b = c["b"] as! [String: Any]
  if let ia = await frame(a["src"] as! String, a["srcTime"] as! Double, 128), let ib = await frame(b["src"] as! String, b["srcTime"] as! Double, 128) {
    let ga = gray(ia), gb = gray(ib)
    var totalDifference: Double = 0
    for (left, right) in zip(ga, gb) {
      totalDifference += abs(left - right)
    }
    let d = totalDifference / Double(ga.count)
    var arr = report["compare"] as! [[String: Any]]; arr.append(["name": c["name"] ?? "", "meanAbsDiff": d]); report["compare"] = arr
  }
}
// contact sheet, 5 per row at 216 px
let tw = 216.0, th = tw * RH / RW, cols = 5.0, n = Double(tiles.count)
let rows = (n / cols).rounded(.up)
let sheet = CGContext(data: nil, width: Int(cols * (tw + 4) + 4), height: Int(rows * (th + 4) + 4), bitsPerComponent: 8, bytesPerRow: 0,
                      space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
sheet.setFillColor(CGColor(gray: 0.1, alpha: 1)); sheet.fill(CGRect(x: 0, y: 0, width: sheet.width, height: sheet.height))
for (i, (_, im)) in tiles.enumerated() {
  let c = Double(i % Int(cols)), r = Double(i / Int(cols))
  sheet.draw(im, in: CGRect(x: 4 + c * (tw + 4), y: Double(sheet.height) - (r + 1) * (th + 4), width: tw, height: th))
}
func save(_ im: CGImage, _ p: String) {
  let rep = NSBitmapImageRep(cgImage: im)
  try? rep.representation(using: .jpeg, properties: [.compressionFactor: 0.82])!.write(to: URL(fileURLWithPath: p))
}
save(sheet.makeImage()!, outDir + "/storyboard.jpg")
for (i, (_, im)) in tiles.enumerated() { save(im, outDir + String(format: "/f%02d.jpg", i)) }
try JSONSerialization.data(withJSONObject: report, options: [.prettyPrinted]).write(to: URL(fileURLWithPath: outDir + "/render.json"))
print("rendered \(tiles.count) frames -> \(outDir)/storyboard.jpg")
