// image_scan <image> [<image> ...]  -> JSON array, one object per image:
//   {path, width, height, sharp (variance of Laplacian on a 512 px grey copy), luma (0-1), dhash (16 hex),
//    ocr: [{text, conf, h (box height, fraction of image)}], labels: [{id, conf}] (Vision scene classification, top 12),
//    faces (count), error?}
// Read-only; nothing is written. Used by asset_library.py (dedupe, quality, sign check, image type).
import Foundation
import CoreGraphics
import ImageIO
import Vision

func load(_ p: String) -> CGImage? {
    guard let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: p) as CFURL, nil) else { return nil }
    let opts: [CFString: Any] = [kCGImageSourceCreateThumbnailFromImageAlways: true, kCGImageSourceThumbnailMaxPixelSize: 4096,
                                 kCGImageSourceCreateThumbnailWithTransform: true]
    return CGImageSourceCreateThumbnailAtIndex(src, 0, opts as CFDictionary) ?? CGImageSourceCreateImageAtIndex(src, 0, nil)
}

func fullSize(_ p: String) -> (Int, Int) {
    guard let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: p) as CFURL, nil),
          let pr = CGImageSourceCopyPropertiesAtIndex(src, 0, nil) as? [CFString: Any] else { return (0, 0) }
    var w = pr[kCGImagePropertyPixelWidth] as? Int ?? 0, h = pr[kCGImagePropertyPixelHeight] as? Int ?? 0
    if let o = pr[kCGImagePropertyOrientation] as? Int, o >= 5 { swap(&w, &h) }
    return (w, h)
}

func grey(_ img: CGImage, _ w: Int, _ h: Int) -> [Float] {
    var buf = [UInt8](repeating: 0, count: w * h)
    let ctx = CGContext(data: &buf, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w, space: CGColorSpaceCreateDeviceGray(),
                        bitmapInfo: CGImageAlphaInfo.none.rawValue)!
    ctx.interpolationQuality = .high
    ctx.draw(img, in: CGRect(x: 0, y: 0, width: w, height: h))
    return buf.map { Float($0) / 255 }
}

func sharpness(_ img: CGImage) -> (Double, Double) {
    let s = 512.0 / Double(max(img.width, img.height)); let w = max(8, Int(Double(img.width) * s)), h = max(8, Int(Double(img.height) * s))
    let g = grey(img, w, h); var sum = 0.0, sum2 = 0.0, n = 0.0, lum = 0.0
    for v in g { lum += Double(v) }
    for y in 1..<(h - 1) { for x in 1..<(w - 1) {
        let i = y * w + x
        let l = Double(4 * g[i] - g[i - 1] - g[i + 1] - g[i - w] - g[i + w]) * 255
        sum += l; sum2 += l * l; n += 1 } }
    let m = sum / n
    return (sum2 / n - m * m, lum / Double(g.count))
}

func dhash(_ img: CGImage) -> String {
    let g = grey(img, 9, 8); var bits: UInt64 = 0
    for y in 0..<8 { for x in 0..<8 { bits <<= 1; if g[y * 9 + x] > g[y * 9 + x + 1] { bits |= 1 } } }
    return String(format: "%016llx", bits)
}

var out: [[String: Any]] = []
for p in CommandLine.arguments.dropFirst() {
    var o: [String: Any] = ["path": p]
    guard let img = load(p) else { o["error"] = "unreadable"; out.append(o); continue }
    let (fw, fh) = fullSize(p); o["width"] = fw; o["height"] = fh
    let (sh, lu) = sharpness(img); o["sharp"] = (sh * 10).rounded() / 10; o["luma"] = (lu * 1000).rounded() / 1000
    o["dhash"] = dhash(img)
    let handler = VNImageRequestHandler(cgImage: img, options: [:])
    let ocr = VNRecognizeTextRequest(); ocr.recognitionLevel = .accurate; ocr.usesLanguageCorrection = false
    ocr.recognitionLanguages = ["ko-KR", "en-US", "zh-Hant", "ja-JP"]
    let cls = VNClassifyImageRequest(); let faces = VNDetectFaceRectanglesRequest()
    try? handler.perform([ocr, cls, faces])
    o["ocr"] = (ocr.results ?? []).compactMap { r -> [String: Any]? in
        guard let c = r.topCandidates(1).first else { return nil }
        return ["text": c.string, "conf": (Double(c.confidence) * 100).rounded() / 100, "h": (Double(r.boundingBox.height) * 1000).rounded() / 1000] }
    o["labels"] = (cls.results ?? []).sorted { $0.confidence > $1.confidence }.prefix(12)
        .map { ["id": $0.identifier, "conf": (Double($0.confidence) * 100).rounded() / 100] as [String: Any] }
    o["faces"] = faces.results?.count ?? 0
    out.append(o)
}
let data = try! JSONSerialization.data(withJSONObject: out, options: [.sortedKeys])
FileHandle.standardOutput.write(data)
