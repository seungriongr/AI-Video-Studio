#!/usr/bin/env python3
"""Mode A only: prepare additive SDR source cuts before graphics and narration.
Requires ffmpeg with zscale/tonemap and ffprobe. Never edits original media.
"""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_spec import validate


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1048576), b''):
            h.update(block)
    return h.hexdigest()


def probe(path, ffprobe):
    result = subprocess.run([ffprobe, '-v', 'error', '-select_streams', 'v:0',
        '-show_streams', '-show_format', '-of', 'json', str(path)],
        check=True, capture_output=True, text=True)
    data = json.loads(result.stdout)
    if not data.get('streams'):
        raise ValueError('no readable video stream: ' + str(path))
    return data


def classify(stream):
    transfer = stream.get('color_transfer')
    for side in stream.get('side_data_list', []):
        if side.get('side_data_type') == 'DOVI configuration record':
            compatibility = side.get('dv_bl_signal_compatibility_id')
            if side.get('dv_profile') != 8 or side.get('bl_present_flag') != 1:
                raise ValueError('Dolby Vision requires a verified compatible base layer; manual review')
            expected = {4: 'arib-std-b67', 1: 'smpte2084', 2: 'bt709'}.get(compatibility)
            if expected is None or transfer != expected:
                raise ValueError('Dolby Vision base-layer/transfer mismatch; manual review')
    if transfer in ('arib-std-b67', 'smpte2084'):
        if stream.get('color_primaries') != 'bt2020' or stream.get('color_space') != 'bt2020nc':
            raise ValueError('HDR primaries/matrix not confirmed; manual review')
        return 'HLG' if transfer == 'arib-std-b67' else 'PQ'
    if transfer == 'bt709' and stream.get('color_primaries') == 'bt709' and stream.get('color_space') == 'bt709':
        return 'SDR'
    raise ValueError('unconfirmed transfer/primaries/matrix: ' + str((transfer, stream.get('color_primaries'), stream.get('color_space'))) + '; inspect source instead of guessing HDR')


def tone_filter(curve='hable', peak=10.0, npl=100.0):
    if curve not in ('hable', 'mobius'):
        raise ValueError('unsupported tone curve')
    if any(type(x) not in (int, float) or not math.isfinite(x) or x <= 0 for x in (peak, npl)):
        raise ValueError('peak and reference white must be finite positive grading parameters')
    return (f'zscale=t=linear:npl={npl:g},format=gbrpf32le,'
            f'tonemap=tonemap={curve}:desat=0:peak={peak:g},'
            'zscale=p=bt709:t=bt709:m=bt709:r=tv,format=yuv420p')


def prepare(spec_path, out_dir, *, mode, ffmpeg='ffmpeg', ffprobe='ffprobe',
            curve='hable', peak=10.0, npl=100.0, fps=30):
    if mode != 'A':
        raise ValueError('HDR preparation is Mode A only; regional Mode B is unchanged')
    spec_path, out_dir = Path(spec_path).resolve(), Path(out_dir).resolve()
    if out_dir.exists():
        raise ValueError('output already exists; choose a new version')
    if type(fps) is not int or not 1 <= fps <= 60:
        raise ValueError('fps must be an integer from1 to60')
    filter_string = tone_filter(curve, peak, npl)
    spec = json.loads(spec_path.read_text())
    errors = validate(spec, files=True)
    if errors:
        raise ValueError('spec preflight: ' + '; '.join(errors))
    tools = {k: shutil.which(v) for k, v in [('ffmpeg', ffmpeg), ('ffprobe', ffprobe)]}
    if not all(tools.values()):
        raise ValueError('ffmpeg/ffprobe missing; no automatic installation or permission changes')
    originals, kinds = {}, {}
    used = {s.get('file', 0) for s in spec['shots']}
    for i in used:
        path = Path(spec['sources'][i]['path']).resolve()
        originals[str(path)] = sha(path)
        kinds[i] = classify(probe(path, tools['ffprobe'])['streams'][0])
    # This helper has an explicit muted-footage contract; it never drops ambience silently.
    if any(kinds[s.get('file', 0)] != 'SDR' and s.get('volume', 1) != 0 for s in spec['shots']):
        raise ValueError('HDR shots must explicitly mute source audio; preserve needed ambience separately first')
    output = copy.deepcopy(spec)
    out_dir.mkdir(parents=True, exist_ok=False)
    receipt = dict(mode='A', source_spec_sha256=sha(spec_path), originals_sha256=originals,
        curve=curve, peak=peak, reference_white_nits=npl, fps=fps,
        parameter_scope='grading choices, not measured camera mastering metadata',
        stages='source HDR base-layer to Rec709 SDR before overlays; no Dolby Vision RPU rendering claim',
        shots=[], status='in_progress')
    receipt_path = out_dir / 'receipt.json'
    def save(): receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2))
    save()
    try:
        for index, shot in enumerate(spec['shots']):
            source_id = shot.get('file', 0)
            if kinds[source_id] == 'SDR':
                receipt['shots'].append(dict(shot=index, action='SDR unchanged'))
                continue
            source = spec['sources'][source_id]['path']
            dest = out_dir / f'shot{index:02d}.mp4'
            filters = (f"trim=duration={shot['dur'] * shot.get('speed', 1):.9f},"
                f"setpts=(PTS-STARTPTS)/{shot.get('speed', 1):g},{filter_string},setsar=1,"
                f"fps={fps},tpad=stop_mode=clone:stop_duration={1/fps:.9f}")
            command = [tools['ffmpeg'], '-v', 'error', '-ss', str(shot['src']), '-i', source,
                '-an', '-vf', filters, '-frames:v', str(math.ceil(shot['dur'] * fps - 1e-8)), '-c:v', 'libx264', '-threads', '2',
                '-preset', 'fast', '-crf', '18', '-color_primaries', 'bt709', '-color_trc', 'bt709',
                '-colorspace', 'bt709', '-color_range', 'tv', '-movflags', '+faststart', '-n', str(dest)]
            subprocess.run(command, check=True, capture_output=True, text=True)
            data = probe(dest, tools['ffprobe']); stream = data['streams'][0]
            if classify(stream) != 'SDR':
                raise ValueError('output is not confirmed Rec709 SDR')
            actual = float(stream.get('duration', data['format']['duration']))
            if actual + .000001 < shot['dur']:
                raise ValueError('graded cut is shorter than its timeline window')
            new_id = len(output['sources'])
            output['sources'].append(dict(path=str(dest), width=stream['width'], height=stream['height'],
                durationUs=round(actual * 1000000)))
            output['shots'][index].update(file=new_id, src=0, speed=1)
            receipt['shots'].append(dict(shot=index, action='HDR to SDR', source=source,
                source_start=shot['src'], source_speed=shot.get('speed', 1),
                timeline_duration=shot['dur'], source_kind=kinds[source_id], output=str(dest), sha256=sha(dest)))
            save()
        if any(sha(path) != digest for path, digest in originals.items()):
            raise ValueError('original media changed during preparation')
        if validate(output, files=True):
            raise ValueError('graded spec failed preflight')
        target = out_dir / 'spec.json'
        target.write_text(json.dumps(output, ensure_ascii=False, indent=2))
        receipt.update(status='prepared_not_visually_approved', spec_sha256=sha(target))
        save()
        return target
    except Exception:
        receipt['status'] = 'failed_no_final_spec'; save()
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('spec'); parser.add_argument('out_dir')
    parser.add_argument('--mode', choices=['A'], required=True)
    parser.add_argument('--ffmpeg', default='ffmpeg'); parser.add_argument('--ffprobe', default='ffprobe')
    parser.add_argument('--curve', choices=['hable', 'mobius'], default='hable')
    parser.add_argument('--peak', type=float, default=10); parser.add_argument('--npl', type=float, default=100)
    parser.add_argument('--fps', type=int, default=30)
    args = vars(parser.parse_args()); source = args.pop('spec'); dest = args.pop('out_dir')
    try: print(prepare(source, dest, **args))
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, str(error) + '\n')

if __name__ == '__main__': main()
