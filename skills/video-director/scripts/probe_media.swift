// Read-only media facts with AVFoundation (works without ffmpeg/ffprobe).
// Prints one JSON object per file: {path, durationUs, width, height, hasAudio, fps}
// width/height are the DISPLAY size (rotation from preferredTransform applied).
// usage: probe_media <file> [file...]
import AVFoundation
import Foundation

for p in CommandLine.arguments.dropFirst() {
  let url = URL(fileURLWithPath: p)
  let asset = AVURLAsset(url: url)
  let dur = try await asset.load(.duration).seconds
  var w = 0.0, h = 0.0, fps = 0.0
  if let v = try await asset.loadTracks(withMediaType: .video).first {
    let size = try await v.load(.naturalSize), t = try await v.load(.preferredTransform)
    let r = CGRect(origin: .zero, size: size).applying(t)
    w = abs(r.width); h = abs(r.height); fps = Double(try await v.load(.nominalFrameRate))
  }
  let hasAudio = !(try await asset.loadTracks(withMediaType: .audio)).isEmpty
  let obj: [String: Any] = ["path": url.path, "durationUs": Int((dur * 1_000_000).rounded()),
                            "width": Int(w.rounded()), "height": Int(h.rounded()), "hasAudio": hasAudio, "fps": fps]
  let data = try JSONSerialization.data(withJSONObject: obj, options: [.sortedKeys])
  print(String(data: data, encoding: .utf8)!)
}
