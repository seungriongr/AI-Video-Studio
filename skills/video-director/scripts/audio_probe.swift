// Read-only measurement of a voice/music file (wav, mp3, m4a, aiff, or the audio of an mp4/mov).
//  - duration, peak dBFS, overall RMS dBFS, RMS of the voiced part (loudness proxy)
//  - speech segments: 20 ms frames above a threshold, gaps shorter than <min_gap> merged
//  - optional: --export <out.m4a> writes the audio track alone (e.g. from a Vrew mp4); never touches the input
// usage: audio_probe <file> [--thr -40] [--min-gap 0.18] [--min-seg 0.12] [--export out.m4a]  > json
import AVFoundation
import Foundation

var args = Array(CommandLine.arguments.dropFirst())
guard let path = args.first else { FileHandle.standardError.write("usage: audio_probe <file> [...]\n".data(using: .utf8)!); exit(2) }
func opt(_ k: String, _ d: Double) -> Double { if let i = args.firstIndex(of: k), i + 1 < args.count { return Double(args[i + 1]) ?? d }; return d }
let thr = opt("--thr", -40), minGap = opt("--min-gap", 0.18), minSeg = opt("--min-seg", 0.12)
let exportPath: String? = { if let i = args.firstIndex(of: "--export"), i + 1 < args.count { return args[i + 1] }; return nil }()

let url = URL(fileURLWithPath: path)
let asset = AVURLAsset(url: url)
guard let track = try await asset.loadTracks(withMediaType: .audio).first else {
  print("{\"error\":\"no audio track\"}"); exit(1) }
let durHeader = try await asset.load(.duration).seconds

let SR = 16000.0
let rd = try AVAssetReader(asset: asset)
let out = AVAssetReaderTrackOutput(track: track, outputSettings: [AVFormatIDKey: kAudioFormatLinearPCM, AVLinearPCMBitDepthKey: 32,
  AVLinearPCMIsFloatKey: true, AVLinearPCMIsBigEndianKey: false, AVLinearPCMIsNonInterleaved: false, AVSampleRateKey: SR, AVNumberOfChannelsKey: 1])
rd.add(out); rd.startReading()
var samples: [Float] = []
while let sb = out.copyNextSampleBuffer(), let bb = CMSampleBufferGetDataBuffer(sb) {
  let len = CMBlockBufferGetDataLength(bb)          // block buffers can be non-contiguous: copy, never read past a pointer
  var chunk = [Float](repeating: 0, count: len / 4)
  _ = chunk.withUnsafeMutableBytes { CMBlockBufferCopyDataBytes(bb, atOffset: 0, dataLength: len / 4 * 4, destination: $0.baseAddress!) }
  samples.append(contentsOf: chunk)
}
let dur = durHeader.isFinite && durHeader > 0 ? durHeader : Double(samples.count) / SR   // some aiff/wav headers carry no duration
func db(_ x: Double) -> Double { x > 1e-9 ? 20 * log10(x) : -120 }
let fr = Int(SR * 0.02)
var frames: [Double] = []
var peak: Float = 0, sumsq = 0.0
for v in samples { peak = max(peak, abs(v)); sumsq += Double(v * v) }
var i = 0
while i + fr <= samples.count {
  var s = 0.0; for k in i..<(i + fr) { s += Double(samples[k] * samples[k]) }
  frames.append(db(sqrt(s / Double(fr)))); i += fr
}
// segments
var segs: [(Double, Double)] = []
var start: Int? = nil
for (k, d) in frames.enumerated() {
  if d > thr { if start == nil { start = k } } else if let s0 = start { segs.append((Double(s0) * 0.02, Double(k) * 0.02)); start = nil }
}
if let s0 = start { segs.append((Double(s0) * 0.02, Double(frames.count) * 0.02)) }
var merged: [(Double, Double)] = []
for s in segs { if let l = merged.last, s.0 - l.1 < minGap { merged[merged.count - 1].1 = s.1 } else { merged.append(s) } }
merged = merged.filter { $0.1 - $0.0 >= minSeg }
var act = 0.0, actN = 0
for (k, d) in frames.enumerated() where d > thr { var s = 0.0; for j in (k * fr)..<((k + 1) * fr) { s += Double(samples[j] * samples[j]) }; act += s; actN += fr }
let r2 = { (x: Double) in x.isFinite ? (x * 1000).rounded() / 1000 : -120 }
var res: [String: Any] = ["path": path, "duration": r2(dur), "sample_rate_measured": SR,
  "peak_db": r2(db(Double(peak))), "rms_db": r2(db(sqrt(sumsq / Double(max(samples.count, 1))))),
  "voiced_rms_db": r2(db(sqrt(act / Double(max(actN, 1))))), "threshold_db": thr, "min_gap": minGap,
  "segments": merged.map { [r2($0.0), r2($0.1)] }]
if let ep = exportPath {
  let eu = URL(fileURLWithPath: ep)
  if FileManager.default.fileExists(atPath: ep) { res["export_error"] = "exists, refusing to overwrite" }
  else if let ex = AVAssetExportSession(asset: asset, presetName: AVAssetExportPresetAppleM4A) {
    ex.outputURL = eu; ex.outputFileType = .m4a
    await ex.export()
    res["export"] = ex.status == .completed ? ep : "failed: \(ex.error?.localizedDescription ?? "?")"
  }
}
FileHandle.standardOutput.write(try JSONSerialization.data(withJSONObject: res, options: [.sortedKeys]))
