// Graphic layer renderer: JSON design -> transparent 1080x1920 PNG (info cards, scrims, progress bars, pictogram arrows,
// badges, brand panels). Words that a person may want to edit stay CapCut texts on top; this draws shapes, numerals and
// pictograms only. Coordinates in canvas px, origin top-left (same canvas as CapCut 1080x1920).
// usage: graphic <design.json> <out.png>
// items: rect {x,y,w,h,r,fill,stroke,sw} · grad {x,y,w,h,from,to,dir:down|up} · circle {cx,cy,r,fill,stroke,sw}
//        line {x1,y1,x2,y2,w,color,dash:[a,b]} · text {x,y,s,size,color,font,align,weight} · arrow {cx,cy,size,dir,color,bg}
// colours "#RRGGBB" or "#RRGGBBAA".
import AppKit
import CoreGraphics
import CoreText
import Foundation

let a = CommandLine.arguments
let J = try JSONSerialization.jsonObject(with: Data(contentsOf: URL(fileURLWithPath: a[1]))) as! [String: Any]
let W = J["w"] as? Int ?? 1080, H = J["h"] as? Int ?? 1920
let ctx = CGContext(data: nil, width: W, height: H, bitsPerComponent: 8, bytesPerRow: W * 4, space: CGColorSpaceCreateDeviceRGB(),
                    bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
ctx.translateBy(x: 0, y: CGFloat(H)); ctx.scaleBy(x: 1, y: -1)          // top-left origin like the design spec
func col(_ s: Any?) -> CGColor {
  guard var h = s as? String, h.hasPrefix("#") else { return CGColor(gray: 0, alpha: 0) }
  h.removeFirst(); if h.count == 6 { h += "FF" }
  let v = UInt64(h, radix: 16) ?? 0
  return CGColor(red: CGFloat((v >> 24) & 255) / 255, green: CGFloat((v >> 16) & 255) / 255, blue: CGFloat((v >> 8) & 255) / 255, alpha: CGFloat(v & 255) / 255)
}
func d(_ o: [String: Any], _ k: String, _ def: Double = 0) -> CGFloat { CGFloat((o[k] as? NSNumber)?.doubleValue ?? def) }
func font(_ o: [String: Any], _ size: CGFloat) -> CTFont {
  if let p = o["font"] as? String, p.hasPrefix("/"), let ds = CTFontManagerCreateFontDescriptorsFromURL(URL(fileURLWithPath: p) as CFURL) as? [CTFontDescriptor], let f = ds.first {
    return CTFontCreateWithFontDescriptor(f, size, nil) }
  let name = (o["font"] as? String) ?? ((o["weight"] as? String) == "bold" ? "PingFangTC-Semibold" : "PingFangTC-Regular")
  return CTFontCreateWithName(name as CFString, size, nil)
}
for o in J["items"] as? [[String: Any]] ?? [] {
  switch o["t"] as? String ?? "" {
  case "rect":
    let r = CGRect(x: d(o, "x"), y: d(o, "y"), width: d(o, "w"), height: d(o, "h"))
    let p = CGPath(roundedRect: r, cornerWidth: d(o, "r"), cornerHeight: d(o, "r"), transform: nil)
    ctx.addPath(p); ctx.setFillColor(col(o["fill"])); ctx.fillPath()
    if o["stroke"] != nil { ctx.addPath(p); ctx.setStrokeColor(col(o["stroke"])); ctx.setLineWidth(d(o, "sw", 2)); ctx.strokePath() }
  case "grad":
    let r = CGRect(x: d(o, "x"), y: d(o, "y"), width: d(o, "w"), height: d(o, "h"))
    let g = CGGradient(colorsSpace: CGColorSpaceCreateDeviceRGB(), colors: [col(o["from"]), col(o["to"])] as CFArray, locations: [0, 1])!
    ctx.saveGState(); ctx.clip(to: r)
    let down = (o["dir"] as? String ?? "down") == "down"
    ctx.drawLinearGradient(g, start: CGPoint(x: r.midX, y: down ? r.minY : r.maxY), end: CGPoint(x: r.midX, y: down ? r.maxY : r.minY), options: [])
    ctx.restoreGState()
  case "circle":
    let r = CGRect(x: d(o, "cx") - d(o, "r"), y: d(o, "cy") - d(o, "r"), width: 2 * d(o, "r"), height: 2 * d(o, "r"))
    ctx.setFillColor(col(o["fill"])); ctx.fillEllipse(in: r)
    if o["stroke"] != nil { ctx.setStrokeColor(col(o["stroke"])); ctx.setLineWidth(d(o, "sw", 2)); ctx.strokeEllipse(in: r) }
  case "line":
    ctx.setStrokeColor(col(o["color"])); ctx.setLineWidth(d(o, "w", 4)); ctx.setLineCap(.round)
    if let ds = o["dash"] as? [NSNumber] { ctx.setLineDash(phase: 0, lengths: ds.map { CGFloat($0.doubleValue) }) } else { ctx.setLineDash(phase: 0, lengths: []) }
    ctx.move(to: CGPoint(x: d(o, "x1"), y: d(o, "y1"))); ctx.addLine(to: CGPoint(x: d(o, "x2"), y: d(o, "y2"))); ctx.strokePath()
    ctx.setLineDash(phase: 0, lengths: [])
  case "text":
    let f = font(o, d(o, "size", 40))
    let line = CTLineCreateWithAttributedString(NSAttributedString(string: o["s"] as? String ?? "", attributes: [.font: f, .foregroundColor: NSColor(cgColor: col(o["color"]))!]))
    let w = CTLineGetTypographicBounds(line, nil, nil, nil)
    let al = o["align"] as? String ?? "center"
    let x = d(o, "x") - (al == "center" ? w / 2 : al == "right" ? w : 0)
    let asc = CTFontGetAscent(f), dsc = CTFontGetDescent(f)
    ctx.saveGState(); ctx.translateBy(x: x, y: d(o, "y") + (asc - dsc) / 2); ctx.scaleBy(x: 1, y: -1)   // y = vertical centre
    ctx.textPosition = .zero; CTLineDraw(line, ctx); ctx.restoreGState()
  case "arrow":   // pictogram badge: circle + bold arrow (wayfinding style), dir left|right|up
    let cx = d(o, "cx"), cy = d(o, "cy"), s = d(o, "size", 140)
    if o["bg"] != nil { ctx.setFillColor(col(o["bg"])); ctx.fillEllipse(in: CGRect(x: cx - s / 2, y: cy - s / 2, width: s, height: s)) }
    ctx.saveGState(); ctx.translateBy(x: cx, y: cy)
    let ang: CGFloat = ["right": 0, "up": -.pi / 2, "left": .pi, "down": .pi / 2][o["dir"] as? String ?? "right"] ?? 0
    ctx.rotate(by: ang)
    let u = s * 0.30, sh = s * 0.085
    let p = CGMutablePath()
    p.move(to: CGPoint(x: -u, y: -sh)); p.addLine(to: CGPoint(x: u * 0.15, y: -sh)); p.addLine(to: CGPoint(x: u * 0.15, y: -u * 0.62))
    p.addLine(to: CGPoint(x: u * 1.05, y: 0)); p.addLine(to: CGPoint(x: u * 0.15, y: u * 0.62)); p.addLine(to: CGPoint(x: u * 0.15, y: sh))
    p.addLine(to: CGPoint(x: -u, y: sh)); p.closeSubpath()
    ctx.addPath(p); ctx.setFillColor(col(o["color"])); ctx.fillPath(); ctx.restoreGState()
  default: break
  }
}
let img = ctx.makeImage()!
let rep = NSBitmapImageRep(cgImage: img)
try rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: a[2]))
print("graphic \(W)x\(H) -> \(a[2])")
