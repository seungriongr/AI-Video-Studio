// map_render — renders an animated map scene (JSON, written by map_scene.py) to an H.264 MP4.
// usage: map_render <scene.json> <out.mp4> [--frames t1,t2,...  out_prefix]   (--frames: PNG stills for QA)
// World coordinates are Web Mercator metres relative to scene.origin; the camera gives centre + metres-per-pixel.
// Every element has optional "in"/"out" times (seconds) and fades over "fade" (default 0.35 s).
import Foundation
import CoreGraphics
import CoreText
import AVFoundation
import AppKit
import ImageIO

typealias J = [String: Any]
func num(_ o: J, _ k: String, _ def: Double = 0) -> Double { (o[k] as? NSNumber)?.doubleValue ?? def }
func cg(_ o: J, _ k: String, _ def: Double = 0) -> CGFloat { CGFloat(num(o, k, def)) }
func color(_ v: Any?, _ alpha: CGFloat = 1) -> CGColor {
  var s = (v as? String) ?? "#000000"; if s.hasPrefix("#") { s.removeFirst() }
  var x: UInt64 = 0; Scanner(string: s).scanHexInt64(&x)
  let a: CGFloat = s.count == 8 ? CGFloat(x & 0xff) / 255 : 1
  let r = s.count == 8 ? (x >> 24) & 0xff : (x >> 16) & 0xff, g = s.count == 8 ? (x >> 16) & 0xff : (x >> 8) & 0xff, b = s.count == 8 ? (x >> 8) & 0xff : x & 0xff
  return CGColor(red: CGFloat(r) / 255, green: CGFloat(g) / 255, blue: CGFloat(b) / 255, alpha: a * alpha)
}
func ease(_ x: Double, _ kind: String = "inout") -> Double {
  let t = max(0, min(1, x))
  switch kind {
  case "linear": return t
  case "out": return 1 - pow(1 - t, 3)
  case "in": return t * t * t
  case "back": let c = 1.70158; return 1 + (c + 1) * pow(t - 1, 3) + c * pow(t - 1, 2)
  default: return t < 0.5 ? 4 * t * t * t : 1 - pow(-2 * t + 2, 3) / 2
  }
}
func vis(_ o: J, _ t: Double) -> CGFloat {  // 0...1 visibility from in/out/fade
  let f = num(o, "fade", 0.35), i = num(o, "in", -1e9), u = num(o, "out", 1e9)
  if t < i || t > u + f { return 0 }
  let a = f > 0 ? min(1, (t - i) / f) : 1, b = f > 0 ? min(1, (u + f - t) / f) : 1
  return CGFloat(max(0, min(a, b)))
}

let args = CommandLine.arguments
guard args.count >= 3, let data = FileManager.default.contents(atPath: args[1]),
      let scene = try JSONSerialization.jsonObject(with: data) as? J else {
  print("usage: map_render <scene.json> <out.mp4> [--frames t1,t2 prefix]"); exit(2) }
let W = Int(num(scene, "w", 1080)), H = Int(num(scene, "h", 1920)), FPS = num(scene, "fps", 30), DUR = num(scene, "dur", 10)
let layers = scene["layers"] as? [J] ?? []
let cams = (scene["camera"] as? [J] ?? []).sorted { num($0, "t") < num($1, "t") }
var fontCache: [String: CTFont] = [:]
let fontMap = scene["fonts"] as? [String: String] ?? [:]
func font(_ name: String?, _ size: CGFloat) -> CTFont {
  let n = name ?? "PingFangTC-Semibold", key = "\(n)@\(size)"
  if let f = fontCache[key] { return f }
  var f: CTFont
  let path = fontMap[n] ?? n
  if path.hasPrefix("/"), let ds = CTFontManagerCreateFontDescriptorsFromURL(URL(fileURLWithPath: path) as CFURL) as? [CTFontDescriptor], let d0 = ds.first {
    f = CTFontCreateWithFontDescriptor(d0, size, nil)
  } else { f = CTFontCreateWithName(n as CFString, size, nil) }
  fontCache[key] = f; return f
}

var imgs: [String: CGImage] = [:]
func imageCache(_ p: String) -> CGImage? {
  if let i = imgs[p] { return i }
  guard let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: p) as CFURL, nil), let i = CGImageSourceCreateImageAtIndex(src, 0, nil) else { return nil }
  imgs[p] = i; return i
}

// camera: position eased between keys, zoom interpolated in log space (feels like a smooth fly)
func camera(_ t: Double) -> (Double, Double, Double, Double) {
  guard let first = cams.first else { return (0, 0, 1, 0) }
  if t <= num(first, "t") { return (num(first, "x"), num(first, "y"), num(first, "mpp", 1), num(first, "rot")) }
  for (a, b) in zip(cams, cams.dropFirst()) where t <= num(b, "t") {
    let p = ease((t - num(a, "t")) / max(1e-6, num(b, "t") - num(a, "t")), (b["ease"] as? String) ?? "inout")
    let z = exp(log(num(a, "mpp", 1)) + (log(num(b, "mpp", 1)) - log(num(a, "mpp", 1))) * p)
    // keep the move proportional to the zoom so a zoom-out-pan-zoom-in reads as one gesture
    return (num(a, "x") + (num(b, "x") - num(a, "x")) * p, num(a, "y") + (num(b, "y") - num(a, "y")) * p, z,
            num(a, "rot") + (num(b, "rot") - num(a, "rot")) * p)
  }
  let l = cams.last!; return (num(l, "x"), num(l, "y"), num(l, "mpp", 1), num(l, "rot"))
}

// pre-built paths in world metres
func pts(_ v: Any?) -> [CGPoint] { (v as? [[Double]] ?? []).map { CGPoint(x: $0[0], y: $0[1]) } }
var pathCache: [Int: CGPath] = [:]
func polyPath(_ idx: Int, _ L: J, closed: Bool) -> CGPath {
  if let p = pathCache[idx] { return p }
  let m = CGMutablePath()
  for ring in (L["geom"] as? [Any] ?? []) {
    let ps = pts(ring); guard ps.count > 1 else { continue }
    m.addLines(between: ps); if closed { m.closeSubpath() }
  }
  pathCache[idx] = m; return m
}
func partial(_ ps: [CGPoint], _ frac: Double) -> ([CGPoint], CGPoint?) {
  guard ps.count > 1 else { return (ps, ps.first) }
  var total = 0.0; for (a, b) in zip(ps, ps.dropFirst()) { total += hypot(Double(b.x - a.x), Double(b.y - a.y)) }
  var left = total * max(0, min(1, frac)), out = [ps[0]]
  for (a, b) in zip(ps, ps.dropFirst()) {
    let d = hypot(Double(b.x - a.x), Double(b.y - a.y))
    if left >= d { out.append(b); left -= d; continue }
    let k = CGFloat(left / max(d, 1e-9)); let p = CGPoint(x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k)
    out.append(p); return (out, p)
  }
  return (out, ps.last)
}

func drawText(_ ctx: CGContext, _ s: String, _ p: CGPoint, _ size: CGFloat, _ fname: String?, _ col: CGColor,
              anchor: String = "c", halo: CGColor? = nil, haloW: CGFloat = 0) -> CGRect {
  let f = font(fname, size)
  let attr = NSAttributedString(string: s, attributes: [.font: f, .foregroundColor: NSColor(cgColor: col)!])
  let line = CTLineCreateWithAttributedString(attr)
  let wdt = CGFloat(CTLineGetTypographicBounds(line, nil, nil, nil)), asc = CTFontGetAscent(f), dsc = CTFontGetDescent(f)
  var x = p.x - wdt / 2; if anchor.contains("l") { x = p.x }; if anchor.contains("r") { x = p.x - wdt }
  let y = p.y - (asc - dsc) / 2
  if let h = halo, haloW > 0 {
    let ha = NSAttributedString(string: s, attributes: [.font: f, .strokeColor: NSColor(cgColor: h)!, .strokeWidth: haloW * 100 / size])
    ctx.textPosition = CGPoint(x: x, y: y); CTLineDraw(CTLineCreateWithAttributedString(ha), ctx)
  }
  ctx.textPosition = CGPoint(x: x, y: y); CTLineDraw(line, ctx)
  return CGRect(x: x, y: y - dsc, width: wdt, height: asc + dsc)
}
func rounded(_ ctx: CGContext, _ r: CGRect, _ rad: CGFloat, fill: CGColor, stroke: CGColor? = nil, lw: CGFloat = 0, shadow: Bool = false) {
  let p = CGPath(roundedRect: r, cornerWidth: min(rad, r.height / 2), cornerHeight: min(rad, r.height / 2), transform: nil)
  ctx.saveGState()
  if shadow { ctx.setShadow(offset: CGSize(width: 0, height: -6), blur: 22, color: CGColor(gray: 0, alpha: 0.22)) }
  ctx.addPath(p); ctx.setFillColor(fill); ctx.fillPath(); ctx.restoreGState()
  if let s = stroke, lw > 0 { ctx.addPath(p); ctx.setStrokeColor(s); ctx.setLineWidth(lw); ctx.strokePath() }
}

func render(_ ctx: CGContext, _ t: Double) {
  let (cx, cy, mpp, rot) = camera(t)
  let Wf = CGFloat(W), Hf = CGFloat(H), k = CGFloat(1 / mpp)
  func scr(_ x: Double, _ y: Double) -> CGPoint {  // world -> screen
    let dx = (x - cx) / mpp, dy = (y - cy) / mpp, r = rot * .pi / 180
    return CGPoint(x: Wf / 2 + CGFloat(dx * cos(r) - dy * sin(r)), y: Hf / 2 + CGFloat(dx * sin(r) + dy * cos(r)))
  }
  ctx.setFillColor(color(scene["bg"] ?? "#F2EFE9")); ctx.fill(CGRect(x: 0, y: 0, width: W, height: H))
  func world() { ctx.translateBy(x: Wf / 2, y: Hf / 2); ctx.rotate(by: CGFloat(rot * .pi / 180)); ctx.scaleBy(x: k, y: k); ctx.translateBy(x: CGFloat(-cx), y: CGFloat(-cy)) }
  for (i, L) in layers.enumerated() {
    let a = vis(L, t); if a <= 0.001 { continue }
    let type = L["type"] as? String ?? ""
    // zoom-dependent visibility: show only between min/max metres-per-pixel (with a soft edge)
    if let mx = L["max_mpp"] as? NSNumber, mpp > mx.doubleValue * 1.3 { continue }
    if let mn = L["min_mpp"] as? NSNumber, mpp < mn.doubleValue / 1.3 { continue }
    var za: CGFloat = 1
    if let mx = L["max_mpp"] as? NSNumber, mpp > mx.doubleValue { za = CGFloat(1 - (mpp - mx.doubleValue) / (mx.doubleValue * 0.3)) }
    let alpha = a * max(0, za) * CGFloat(num(L, "alpha", 1))
    ctx.saveGState(); ctx.setAlpha(alpha)
    switch type {
    case "area":
      world(); ctx.addPath(polyPath(i, L, closed: true)); ctx.setFillColor(color(L["fill"])); ctx.fillPath()
      if let s = L["stroke"] { ctx.addPath(polyPath(i, L, closed: true)); ctx.setStrokeColor(color(s)); ctx.setLineWidth(cg(L, "stroke_px", 1) * CGFloat(mpp)); ctx.strokePath() }
    case "lines":
      world(); let p = polyPath(i, L, closed: false)
      let wpx = cg(L, "width_px", 0), wm = cg(L, "width_m", 0)
      let lw = max(wpx * CGFloat(mpp), wm, cg(L, "min_px", 0) * CGFloat(mpp))
      ctx.setLineCap(.round); ctx.setLineJoin(.round)
      if let dash = L["dash_px"] as? [Double] { ctx.setLineDash(phase: 0, lengths: dash.map { CGFloat($0 * mpp) }); ctx.setLineCap(.butt) }
      if let c = L["casing"] { ctx.addPath(p); ctx.setStrokeColor(color(c)); ctx.setLineWidth(lw + cg(L, "casing_px", 2) * 2 * CGFloat(mpp)); ctx.strokePath() }
      ctx.addPath(p); ctx.setStrokeColor(color(L["color"])); ctx.setLineWidth(lw); ctx.strokePath()
    case "glow":  // street segments revealed by their walking time: [x1,y1,x2,y2,tReveal]
      world(); ctx.setLineCap(.round)
      let segs = L["segs"] as? [[Double]] ?? [], speed = num(L, "speed", 1), t0 = num(L, "in"), lw = cg(L, "width_px", 6) * CGFloat(mpp)
      let blob = cg(L, "blob_px", 0) * CGFloat(mpp)  // > 0: soft filled area (wide, faint strokes merge into one shape)
      for pass in 0..<2 {
        if blob > 0 { ctx.setStrokeColor(color(L["color"], pass == 0 ? CGFloat(num(L, "blob_alpha", 0.22)) : CGFloat(num(L, "line_alpha", 0.55)))); ctx.setLineWidth(pass == 0 ? blob : lw) }
        else { ctx.setStrokeColor(color(L["color"], pass == 0 ? 0.28 : 1)); ctx.setLineWidth(pass == 0 ? lw * 3 : lw) }
        if pass == 0 && blob > 0 { ctx.saveGState(); ctx.setAlpha(alpha * CGFloat(num(L, "blob_alpha", 0.22))); ctx.beginTransparencyLayer(auxiliaryInfo: nil) }
        let m = CGMutablePath()
        for s in segs where t0 + s[4] / speed <= t { m.move(to: CGPoint(x: s[0], y: s[1])); m.addLine(to: CGPoint(x: s[2], y: s[3])) }
        if pass == 0 && blob > 0 {  // one shape: draw opaque inside a transparency layer so overlaps do not stack
          ctx.setStrokeColor(color(L["color"])); ctx.addPath(m); ctx.strokePath(); ctx.endTransparencyLayer(); ctx.restoreGState()
        } else { ctx.addPath(m); ctx.strokePath() }
      }
    case "route":
      let ps = pts(L["line"]); let t0 = num(L, "draw_in", num(L, "in")), t1 = num(L, "draw_out", t0 + 2)
      let (sub, head) = partial(ps, ease((t - t0) / max(1e-6, t1 - t0), (L["ease"] as? String) ?? "inout"))
      ctx.saveGState(); world(); ctx.setLineCap(.round); ctx.setLineJoin(.round)
      let lw = cg(L, "width_px", 14) * CGFloat(mpp)
      if sub.count > 1 {
        ctx.addLines(between: sub); ctx.setStrokeColor(color(L["casing"] ?? "#FFFFFF")); ctx.setLineWidth(lw + cg(L, "casing_px", 5) * 2 * CGFloat(mpp)); ctx.strokePath()
        ctx.addLines(between: sub); ctx.setStrokeColor(color(L["color"])); ctx.setLineWidth(lw)
        if let dash = L["dash_px"] as? [Double] { ctx.setLineDash(phase: 0, lengths: dash.map { CGFloat($0 * mpp) }) }
        ctx.strokePath()
      }
      ctx.restoreGState()
      if let h = head, (L["walker"] as? Bool ?? true), t < t1 + 0.4 {
        let p = scr(Double(h.x), Double(h.y)), r = cg(L, "walker_px", 13)
        ctx.setFillColor(color("#FFFFFF")); ctx.fillEllipse(in: CGRect(x: p.x - r - 4, y: p.y - r - 4, width: 2 * r + 8, height: 2 * r + 8))
        ctx.setFillColor(color(L["color"])); ctx.fillEllipse(in: CGRect(x: p.x - r, y: p.y - r, width: 2 * r, height: 2 * r))
      }
    case "ring":  // pulse ring in screen px around a world point
      let p = scr(num(L, "x"), num(L, "y")), period = num(L, "period", 1.6), ph = (t - num(L, "in")).truncatingRemainder(dividingBy: period) / period
      let r0 = cg(L, "r_px", 30), r = r0 + CGFloat(ph) * cg(L, "grow_px", 70)
      ctx.setStrokeColor(color(L["color"], CGFloat(1 - ph))); ctx.setLineWidth(cg(L, "lw", 6))
      ctx.strokeEllipse(in: CGRect(x: p.x - r, y: p.y - r, width: 2 * r, height: 2 * r))
    case "circle":  // world-radius circle (service area), drawn on clockwise
      let p = scr(num(L, "x"), num(L, "y")), r = CGFloat(num(L, "r_m") / mpp)
      let f = ease((t - num(L, "in")) / max(0.01, num(L, "draw", 1.2)), "inout")
      if let fl = L["fill"] { ctx.setFillColor(color(fl, CGFloat(f))); ctx.fillEllipse(in: CGRect(x: p.x - r, y: p.y - r, width: 2 * r, height: 2 * r)) }
      ctx.setStrokeColor(color(L["color"])); ctx.setLineWidth(cg(L, "lw", 5)); if let d = L["dash"] as? [Double] { ctx.setLineDash(phase: 0, lengths: d.map { CGFloat($0) }) }
      ctx.addArc(center: p, radius: r, startAngle: .pi / 2, endAngle: .pi / 2 - CGFloat(f) * 2 * .pi, clockwise: true); ctx.strokePath()
    case "pin":  // brand pin: circle with a letter + optional label pill, pops in with overshoot
      let p0 = scr(num(L, "x"), num(L, "y")), s = CGFloat(ease((t - num(L, "in")) / 0.45, "back"))
      let r = cg(L, "r_px", 34) * max(0, s); guard r > 0.5 else { break }
      let p = CGPoint(x: p0.x, y: p0.y + cg(L, "lift_px", 0))
      ctx.setShadow(offset: CGSize(width: 0, height: -4), blur: 14, color: CGColor(gray: 0, alpha: 0.28))
      ctx.setFillColor(color(L["ring"] ?? "#FFFFFF")); ctx.fillEllipse(in: CGRect(x: p.x - r - 6, y: p.y - r - 6, width: 2 * r + 12, height: 2 * r + 12))
      ctx.setShadow(offset: .zero, blur: 0, color: nil)
      ctx.setFillColor(color(L["fill"] ?? "#FFC700")); ctx.fillEllipse(in: CGRect(x: p.x - r, y: p.y - r, width: 2 * r, height: 2 * r))
      if let g = L["glyph"] as? String { _ = drawText(ctx, g, p, r * 1.05, L["font"] as? String, color(L["glyph_color"] ?? "#141414")) }
    case "badge":  // subway exit / station badge, screen-sized, anchored to a world point
      let p0 = scr(num(L, "x"), num(L, "y")); let s = CGFloat(ease((t - num(L, "in")) / 0.35, "back")); guard s > 0.02 else { break }
      let p = CGPoint(x: p0.x + cg(L, "dx"), y: p0.y - cg(L, "dy"))
      if L["dx"] != nil || L["dy"] != nil {  // nudged off a neighbour: leader line + dot at the true position
        ctx.setStrokeColor(color(L["fill"] ?? "#3E7B4F")); ctx.setLineWidth(3); ctx.move(to: p0); ctx.addLine(to: p); ctx.strokePath()
        ctx.setFillColor(color(L["fill"] ?? "#3E7B4F")); ctx.fillEllipse(in: CGRect(x: p0.x - 6, y: p0.y - 6, width: 12, height: 12))
      }
      let size = cg(L, "size", 44) * s, txt = L["text"] as? String ?? ""
      let f = font(L["font"] as? String, size)
      let wdt = CGFloat(CTLineGetTypographicBounds(CTLineCreateWithAttributedString(NSAttributedString(string: txt, attributes: [.font: f])), nil, nil, nil))
      let padx = size * 0.42, h = size * 1.45, wbox = max(h, wdt + padx * 2)
      let box = CGRect(x: p.x - wbox / 2, y: p.y - h / 2, width: wbox, height: h)
      rounded(ctx, box.insetBy(dx: -3, dy: -3), cg(L, "radius", 14) * s + 3, fill: color(L["edge"] ?? "#FFFFFF"), shadow: true)
      rounded(ctx, box, cg(L, "radius", 14) * s, fill: color(L["fill"] ?? "#3E7B4F"))
      _ = drawText(ctx, txt, p, size, L["font"] as? String, color(L["color"] ?? "#FFFFFF"))
    case "label":  // text at a world point (or screen sx/sy), optional pill background
      var p = L["sx"] != nil ? CGPoint(x: cg(L, "sx"), y: CGFloat(H) - cg(L, "sy")) : scr(num(L, "x"), num(L, "y"))
      p.x += cg(L, "dx"); p.y -= cg(L, "dy")
      let size = cg(L, "size", 36), txt = L["text"] as? String ?? "", anchor = L["anchor"] as? String ?? "c"
      if let bg = L["bg"] {
        let f = font(L["font"] as? String, size)
        let wdt = CGFloat(CTLineGetTypographicBounds(CTLineCreateWithAttributedString(NSAttributedString(string: txt, attributes: [.font: f])), nil, nil, nil))
        let pad = size * 0.55, h = size * 1.7
        var x = p.x - wdt / 2 - pad; if anchor.contains("l") { x = p.x - pad }; if anchor.contains("r") { x = p.x - wdt - pad }
        rounded(ctx, CGRect(x: x, y: p.y - h / 2, width: wdt + 2 * pad, height: h), cg(L, "radius", h / 2), fill: color(bg), stroke: L["border"] != nil ? color(L["border"]) : nil, lw: cg(L, "border_px", 0), shadow: L["shadow"] as? Bool ?? true)
      }
      _ = drawText(ctx, txt, p, size, L["font"] as? String, color(L["color"] ?? "#141414"), anchor: anchor,
                   halo: L["halo"] != nil ? color(L["halo"]) : nil, haloW: cg(L, "halo_px", 0))
    case "card":  // screen card: rows of text [{text,size,color,font}], slides up while fading in
      let slide = CGFloat(1 - ease((t - num(L, "in")) / 0.5, "out")) * 40
      let r = CGRect(x: cg(L, "sx"), y: CGFloat(H) - cg(L, "sy") - cg(L, "h") - slide, width: cg(L, "w"), height: cg(L, "h"))
      rounded(ctx, r, cg(L, "radius", 28), fill: color(L["fill"] ?? "#FFFFFF"), stroke: L["border"] != nil ? color(L["border"]) : nil, lw: cg(L, "border_px", 0), shadow: true)
      if let accent = L["accent"] { rounded(ctx, CGRect(x: r.minX, y: r.minY, width: cg(L, "accent_w", 14), height: r.height), 7, fill: color(accent)) }
      var y = r.maxY - cg(L, "pad", 30)
      for row in L["rows"] as? [J] ?? [] {
        let size = cg(row, "size", 36); y -= size * 0.9
        _ = drawText(ctx, row["text"] as? String ?? "", CGPoint(x: r.minX + cg(L, "pad", 30) + cg(L, "accent_w", 0), y: y), size, row["font"] as? String, color(row["color"] ?? "#141414"), anchor: "l")
        y -= size * CGFloat(num(row, "gap", 0.55))
      }
    case "counter":  // number that runs from v0 to v1 with a format, e.g. "{v} m"
      let p = L["sx"] != nil ? CGPoint(x: cg(L, "sx"), y: CGFloat(H) - cg(L, "sy")) : scr(num(L, "x"), num(L, "y"))
      let f = ease((t - num(L, "run_in", num(L, "in"))) / max(0.01, num(L, "run", 1.5)), "out")
      let v = num(L, "v0") + (num(L, "v1") - num(L, "v0")) * f
      let s = (L["fmt"] as? String ?? "{v}").replacingOccurrences(of: "{v}", with: String(Int(v.rounded())))
      _ = drawText(ctx, s, p, cg(L, "size", 48), L["font"] as? String, color(L["color"] ?? "#141414"), anchor: L["anchor"] as? String ?? "c",
                   halo: L["halo"] != nil ? color(L["halo"]) : nil, haloW: cg(L, "halo_px", 0))
    case "image":  // photo card: screen rect, rounded, slow push-in (Ken Burns) toward focus fx,fy (0..1 of the image)
      guard let path = L["path"] as? String, let img = imageCache(path) else { break }
      let slide = CGFloat(1 - ease((t - num(L, "in")) / 0.6, "out"))
      var r = CGRect(x: cg(L, "sx"), y: CGFloat(H) - cg(L, "sy") - cg(L, "h"), width: cg(L, "w"), height: cg(L, "h"))
      let grow = CGFloat(num(L, "pop", 0.08)) * slide; r = r.insetBy(dx: r.width * grow / 2, dy: r.height * grow / 2)
      var rad = cg(L, "radius", 32), edge = cg(L, "edge_px", 8)
      if let ex = L["expand"] as? [Double], ex.count == 2 {  // grow to the full frame (match cut into the real footage)
        let e = CGFloat(ease((t - ex[0]) / max(0.01, ex[1] - ex[0]), "inout"))
        r = CGRect(x: r.minX * (1 - e), y: r.minY * (1 - e), width: r.width + (CGFloat(W) - r.width) * e, height: r.height + (CGFloat(H) - r.height) * e)
        rad *= (1 - e); edge *= (1 - e)
      }
      ctx.saveGState(); ctx.setShadow(offset: CGSize(width: 0, height: -10), blur: 30, color: CGColor(gray: 0, alpha: 0.3))
      ctx.addPath(CGPath(roundedRect: r, cornerWidth: rad, cornerHeight: rad, transform: nil)); ctx.setFillColor(color(L["edge"] ?? "#FFFFFF")); ctx.fillPath(); ctx.restoreGState()
      let inner = r.insetBy(dx: edge, dy: edge)
      ctx.saveGState(); ctx.addPath(CGPath(roundedRect: inner, cornerWidth: max(0, rad - 6), cornerHeight: max(0, rad - 6), transform: nil)); ctx.clip()
      let iw = CGFloat(img.width), ih = CGFloat(img.height)
      let zoom = 1 + CGFloat(num(L, "zoom", 0.12)) * CGFloat(max(0, min(1, (t - num(L, "in")) / max(0.1, num(L, "out", num(L, "in") + 4) - num(L, "in")))))
      let s0 = max(inner.width / iw, inner.height / ih) * zoom
      let fx = cg(L, "fx", 0.5), fy = cg(L, "fy", 0.5)
      var ox = inner.midX - fx * iw * s0, oy = inner.midY - (1 - fy) * ih * s0
      ox = min(inner.minX, max(inner.maxX - iw * s0, ox)); oy = min(inner.minY, max(inner.maxY - ih * s0, oy))
      ctx.interpolationQuality = .high; ctx.draw(img, in: CGRect(x: ox, y: oy, width: iw * s0, height: ih * s0)); ctx.restoreGState()
      if let cap = L["caption"] as? String, (L["expand"] as? [Double]).map({ t < $0[0] }) ?? true {
        let size = cg(L, "caption_size", 34)
        rounded(ctx, CGRect(x: inner.minX + 18, y: inner.minY + 18, width: CGFloat(cap.count) * size * 0.62 + 44, height: size * 1.7), size * 0.85, fill: color(L["caption_bg"] ?? "#141414CC"))
        _ = drawText(ctx, cap, CGPoint(x: inner.minX + 40, y: inner.minY + 18 + size * 0.85), size, L["font"] as? String, color(L["caption_color"] ?? "#FFFFFF"), anchor: "l")
      }
    case "rect":  // screen rectangle (vignette bars, gradient-free shading)
      ctx.setFillColor(color(L["fill"])); ctx.fill(CGRect(x: cg(L, "sx"), y: CGFloat(H) - cg(L, "sy") - cg(L, "h"), width: cg(L, "w"), height: cg(L, "h")))
    case "gradient":  // vertical screen gradient band (legibility under titles)
      let y0 = CGFloat(H) - cg(L, "sy") - cg(L, "h"), g = CGGradient(colorsSpace: CGColorSpaceCreateDeviceRGB(), colors: [color(L["bottom"] ?? "#F2EFE900"), color(L["top"] ?? "#F2EFE9")] as CFArray, locations: [0, 1])!
      ctx.drawLinearGradient(g, start: CGPoint(x: 0, y: y0), end: CGPoint(x: 0, y: y0 + cg(L, "h")), options: [])
    default: break
    }
    ctx.restoreGState()
  }
}

func makeCtx(_ data: UnsafeMutableRawPointer?, _ bpr: Int) -> CGContext {
  let c = CGContext(data: data, width: W, height: H, bitsPerComponent: 8, bytesPerRow: bpr, space: CGColorSpaceCreateDeviceRGB(),
                    bitmapInfo: CGImageAlphaInfo.premultipliedFirst.rawValue)!
  c.setAllowsAntialiasing(true); c.setShouldAntialias(true); c.interpolationQuality = .high; return c
}

if let fi = args.firstIndex(of: "--frames"), args.count > fi + 2 {
  for ts in args[fi + 1].split(separator: ",") {
    let t = Double(ts) ?? 0, c = makeCtx(nil, 0); render(c, t)
    let url = URL(fileURLWithPath: "\(args[fi + 2])_\(String(format: "%05.2f", t)).png")
    let dest = CGImageDestinationCreateWithURL(url as CFURL, "public.png" as CFString, 1, nil)!
    CGImageDestinationAddImage(dest, c.makeImage()!, nil); CGImageDestinationFinalize(dest)
  }
  print("frames ->", args[fi + 2]); exit(0)
}

let out = URL(fileURLWithPath: args[2]); try? FileManager.default.removeItem(at: out)
let writer = try! AVAssetWriter(outputURL: out, fileType: .mp4)
let vin = AVAssetWriterInput(mediaType: .video, outputSettings: [AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: W, AVVideoHeightKey: H,
  AVVideoCompressionPropertiesKey: [AVVideoAverageBitRateKey: Int(num(scene, "bitrate", 16_000_000)), AVVideoProfileLevelKey: AVVideoProfileLevelH264HighAutoLevel]])
vin.expectsMediaDataInRealTime = false
let adaptor = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: vin, sourcePixelBufferAttributes: [
  kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32ARGB, kCVPixelBufferWidthKey as String: W, kCVPixelBufferHeightKey as String: H])
writer.add(vin); writer.startWriting(); writer.startSession(atSourceTime: .zero)
let n = Int((DUR * FPS).rounded())
for i in 0..<n {
  while !vin.isReadyForMoreMediaData { usleep(2000) }
  var pb: CVPixelBuffer?; CVPixelBufferPoolCreatePixelBuffer(nil, adaptor.pixelBufferPool!, &pb); let buf = pb!
  CVPixelBufferLockBaseAddress(buf, [])
  render(makeCtx(CVPixelBufferGetBaseAddress(buf), CVPixelBufferGetBytesPerRow(buf)), Double(i) / FPS)
  CVPixelBufferUnlockBaseAddress(buf, [])
  adaptor.append(buf, withPresentationTime: CMTime(value: CMTimeValue(i), timescale: CMTimeScale(FPS)))
}
vin.markAsFinished()
let sem = DispatchSemaphore(value: 0); writer.finishWriting { sem.signal() }; sem.wait()
if writer.status != .completed { print("FAILED:", writer.error?.localizedDescription ?? "?"); exit(1) }
print("rendered \(n) frames \(W)x\(H) @\(Int(FPS)) -> \(args[2])")
