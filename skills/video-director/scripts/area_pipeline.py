#!/usr/bin/env python3
"""Mode B adapter: freshness/identity gate → existing area engine → additive specs/drafts.

Observations are collected by the agent through supported connectors/browser UI.
This script never fetches private map APIs or modifies the shared engine/data.
"""
import argparse
import copy
import datetime as dt
import hashlib
import importlib.util
import json
import math
import os
import re
from pathlib import Path
import subprocess
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from area_context import business_hours_text, facts_report, contextual_facts, apply_context, service_errors
import regional_features


def load(path):
    return json.loads(Path(path).expanduser().read_text())


def sha(path):
    h = hashlib.sha256()
    with Path(path).expanduser().open('rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def gate(cfg, evidence, today=None):
    now = dt.datetime.now(dt.timezone.utc)
    if today is not None:
        now = dt.datetime.combine(today, dt.time(12), tzinfo=dt.timezone.utc)
    errors = []
    src = {s['id']: s for s in evidence.get('sources', [])}
    if len(src) != len(evidence.get('sources', [])):
        errors.append('duplicate source IDs')
    for s in src.values():
        try:
            if sha(s['artifact']) != s['sha256']:
                errors.append('source changed: ' + s['id'])
            if s['kind'] in ('official_live', 'naver_live', 'landmark_live'):
                checked = dt.datetime.fromisoformat(s['checked_at'])
                acquired = dt.datetime.fromisoformat(s['acquired_at'])
                if checked.tzinfo is None or acquired.tzinfo is None:
                    raise ValueError('live timestamps must include a UTC offset')
                max_age = dt.timedelta(hours=cfg.get('evidence_max_age_hours', 24))
                if not 0 <= (now - checked).total_seconds() <= max_age.total_seconds() or not 0 <= (checked - acquired).total_seconds() <= max_age.total_seconds():
                    errors.append('stale live evidence: ' + s['id'])
                if not s.get('url', '').startswith('https://') or not s.get('method'):
                    errors.append('live evidence lacks URL/method: ' + s['id'])
        except (OSError, KeyError, ValueError):
            errors.append('missing/invalid source: ' + s.get('id', '?'))
    db = {b['id']: b for b in load(cfg['db'])['branches']}
    records = {b['id']: b for b in evidence.get('branches', [])}
    errors.extend(service_errors(cfg, db, records))
    errors.extend(regional_features.evidence_errors(cfg,evidence))
    for asset in load(cfg['visuals'])['assets']:
        if asset.get('rights') in ('owned','partner-licensed') and not Path(asset.get('file','')).expanduser().is_file():
            errors.append('authorized visual file missing: ' + asset.get('branch','?'))
        if asset.get('source_kind') == 'brand-site' and asset.get('rights') in ('owned','partner-licensed'):
            try:
                if not asset.get('authorization',{}).get('scope') or not asset['authorization'].get('basis'):
                    errors.append('official photo lacks project authorization: ' + asset['branch'])
                if not asset.get('source_url','').startswith('https://') or sha(asset['file']) != asset['sha256']:
                    errors.append('official photo source/hash invalid: ' + asset['branch'])
                if asset.get('preserve_full_storefront') and not (asset.get('width',0)>0 and asset.get('height',0)>0):
                    errors.append('official photo missing dimensions: ' + asset['branch'])
            except (OSError,KeyError,TypeError):
                errors.append('official photo missing file/provenance')
    if cfg.get('voice_inputs'):
        from srt_split import norm, parse_srt
        if set(cfg['voice_inputs']) != set(cfg['langs']):
            errors.append('voice inputs must cover every language')
        for L, files in cfg['voice_inputs'].items():
            timing = {}
            for key in ('audio','timing','plan','srt'):
                if not Path(files.get(key,'')).expanduser().is_file():
                    errors.append('missing measured voice input: ' + L + ':' + key)
            try:
                timing = load(files['timing']); points = timing['starts'] + [timing['dur']]
                if len(timing['starts']) != len(cfg['branches'])+4 or not all(type(x) in (int,float) and math.isfinite(x) and x>=0 for x in points) or points[0]!=0 or not 0 < timing['dur'] <= 35 or any(b<=a for a,b in zip(points,points[1:])):
                    errors.append('invalid measured voice section timing: '+L)
            except (OSError,KeyError,ValueError,TypeError):
                errors.append('missing/invalid measured voice timing: '+L)
            try:
                rows = load(files['plan'])
                cues = parse_srt(Path(files['srt']).expanduser().read_text(encoding='utf-8-sig'))
                if not rows or len(rows) != len(cues) or any(norm(r['text']) != norm(c[2]) for r,c in zip(rows,cues)):
                    errors.append('voice plan/SRT text differs: '+L)
                for row in rows:
                    if not all(isinstance(row[k],(int,float)) and math.isfinite(row[k]) for k in ('start','end')) or not 0 <= row['start'] < row['end'] <= timing['dur']:
                        errors.append('invalid voice plan window: '+L)
            except (OSError,KeyError,ValueError,TypeError):
                errors.append('missing/invalid measured voice plan or SRT: '+L)
            if cfg.get('require_voice_alignment') or files.get('alignment'):
                try:
                    from vrew_align import verify_audit
                    verify_audit(files,timing)
                except (OSError,KeyError,ValueError,TypeError):
                    errors.append('missing/invalid source-anchored voice alignment: '+L)
    for b in cfg['branches']:
        r = records.get(b['id'], {}); stored = db.get(b['id'], {})
        if r.get('identity') != 'matched_name_and_address':
            errors.append('identity not matched: ' + b['id'])
        if src.get(r.get('official_source'), {}).get('kind') != 'official_live' or src.get(r.get('naver_source'), {}).get('kind') != 'naver_live':
            errors.append('missing official/Naver evidence: ' + b['id'])
        if cfg.get('show_official_business_hours'):
            fields = r.get('official_fields',{})
            if fields.get('hours_scope') != 'shop_business_hours' or fields.get('hours_source') != r.get('official_source'):
                errors.append('displayed shop hours lack explicit official scope: ' + b['id'])
        for field in ('addr', 'hours', 'status'):
            if stored.get(field) != r.get('official_fields', {}).get(field):
                errors.append('DB differs from official observation: ' + b['id'] + ':' + field)
        if not r.get('naver_walk', {}).get('exit') or r.get('naver_walk', {}).get('mode') != 'walk':
            errors.append('missing observed Naver walking candidate: ' + b['id'])
        assets = [a for a in load(cfg['visuals'])['assets'] if a['branch'] == b['id'] and a.get('rights') in ('owned', 'partner-licensed')]
        if not assets and not r.get('visual_fallback_reason'):
            errors.append('missing visual or explicit map-only fallback: ' + b['id'])
        if r.get('footage_verification') not in ('storefront_and_entry', 'storefront', 'none') or not r.get('footage_note'):
            errors.append('missing honest footage verification scope: ' + b['id'])
    if not evidence.get('scope_note') or not evidence.get('map_estimate_policy'):
        errors.append('missing regional scope / map estimate policy')
    langs = cfg.get('langs', [])
    if not langs or len(langs)!=len(set(langs)) or any(x not in ('TW','JA','EN') for x in langs):
        errors.append('langs must be a nonempty unique subset of TW, JA, EN')
    return errors


def public_copy(scene, spec):
    texts = [r['text'] for x in scene['layers'] if x.get('type') == 'card' for r in x.get('rows', []) if r.get('text')]
    texts += [x['text'] for x in scene['layers'] if x.get('text')]
    texts += [x['text'] for x in spec['texts']]
    return texts


def service_copy_errors(texts, allowed_business_hours=()):
    """Reject unscoped business-opening claims; allow only exact approved official-hours rows."""
    bad = []
    for text in texts:
        if text in allowed_business_hours:
            continue
        if re.search(r'\d{1,2}:\d{2}', text) and re.search(r'\b(?:opens?|closes?|opening|closing|shop hours)\b|開門|开门|開到|營業|营业|営業時間|開店|閉店|営業', text, re.I):
            bad.append('storage data expressed as partner-shop business hours: ' + text)
    return bad


def resolve_config_paths(cfg, base):
    """Subprocesses do not expand tilde; use explicit paths without changing input data."""
    cfg = copy.deepcopy(cfg)
    def resolve(value):
        path = Path(value).expanduser()
        return str((path if path.is_absolute() else base / path).resolve())
    for key in ('db','osm','visuals','brand','pack','evidence','drafts','output'):
        if cfg.get(key): cfg[key] = resolve(cfg[key])
    for voice in cfg.get('voice_inputs',{}).values():
        for key in ('audio','timing','plan','srt','alignment'):
            if voice.get(key): voice[key] = resolve(voice[key])
    return cfg


def materialize_visual_paths(cfg, project, tag, base):
    data = load(cfg['visuals'])
    changed = False
    for asset in data['assets']:
        for key in ('file','source'):
            value = asset.get(key)
            if not value or value.startswith(('https://','http://')): continue
            path = Path(value).expanduser()
            absolute = str((path if path.is_absolute() else base / path).resolve())
            if absolute != value:
                asset[key] = absolute; changed = True
    if changed:
        target = project / 'area' / f'visuals_{tag}.json'
        if target.exists(): raise ValueError('normalized visual index exists; choose a new tag')
        target.write_text(json.dumps(data,ensure_ascii=False,indent=2))
        cfg['visuals'] = str(target)


def draft_names(cfg, tag):
    date = dt.date.fromisoformat(cfg['date']).strftime('%Y%m%d')
    names = [f"{cfg['draft_prefix']}_{lang}_discovery_{tag}_{date}" for lang in cfg['langs']]
    if any(Path(n).name != n or n.startswith('.') or any(c in n for c in ('\\','\n','\r','\0')) for n in names):
        raise ValueError('draft names must be single safe directory names')
    return names


def draft_root(cfg, engine):
    if cfg.get('drafts'):
        return Path(cfg['drafts']).expanduser().resolve()
    spec = importlib.util.spec_from_file_location('pipeline_studio_config', engine / 'scripts/studio_config.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return Path(module.load()['drafts']).expanduser().resolve()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('command', choices=['gate', 'stills', 'produce'])
    ap.add_argument('config', type=Path)
    ap.add_argument('project', type=Path)
    ap.add_argument('--engine', type=Path, default=Path(__file__).resolve().parent.parent)
    ap.add_argument('--tag', default='v3')
    args = ap.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', args.tag):
        ap.error('invalid additive tag')
    args.config = args.config.resolve(); args.project = args.project.resolve(); args.engine = args.engine.expanduser().resolve()
    os.chdir(args.config.parent)  # data paths are relative to the area config, not the caller's cwd
    cfg = resolve_config_paths(load(args.config), args.config.parent); evidence = load(cfg['evidence']); errors = gate(cfg, evidence)
    if errors:
        print(json.dumps({'gate': 'FAIL', 'errors': errors}, ensure_ascii=False)); return 2
    if args.command == 'gate':
        print('PASS: fresh observations, identities, local DB and visual scopes'); return 0
    # The original reusable engine is imported read-only; no per-area generator.
    engine = args.engine.expanduser().resolve(); sys.path.insert(0, str(engine / 'scripts'))
    spec = importlib.util.spec_from_file_location('area_guide', engine / 'scripts/area_guide.py')
    A = importlib.util.module_from_spec(spec); spec.loader.exec_module(A)
    if cfg.get('station_contexts'):
        original_fit = A.fit_mpp
        def fit_multistation(points, width, height, lo, hi):
            if hi >= 3.0:
                hi = max(hi, (max(x for x,y in points)-min(x for x,y in points))/width, (max(y for x,y in points)-min(y for x,y in points))/height)
            return original_fit(points, width, height, lo, hi)
        A.fit_mpp = fit_multistation
    P = args.project.resolve(); P.mkdir(parents=True, exist_ok=True)
    for d in ('area', 'render', 'specs', 'review', 'graphics'):
        (P / d).mkdir(exist_ok=True)
    names = draft_names(cfg, args.tag)
    root = draft_root(cfg, engine)
    protected = [P / 'area' / f'facts_{args.tag}.json', P / 'area' / f'facts_{args.tag}.md', P / 'area' / f'map_comparison_{args.tag}.json', P / 'area' / f'visuals_{args.tag}.json']
    for L, name in zip(cfg['langs'], names):
        protected += [P / 'render' / f'{L}_{args.tag}_scene.json']
        if args.command == 'produce':
            protected += [root / name, P / 'render' / f'{L}_{args.tag}_map.mp4', P / 'specs' / f'{L}_{args.tag}.json',
                          P / 'specs' / f'{L}_{args.tag}_voicefit.json', P / 'specs' / f'{L}_{args.tag}_voiced.json',
                          P / 'review' / f'{L}_{args.tag}_public_copy.json']
        if cfg.get('voice_inputs'):
            protected.append(P / 'area' / f'{L}_{args.tag}_voice_probe.json')
    if args.command == 'produce':
        protected.append(P / 'area' / f'build_receipt_{args.tag}.json')
    if any(p.exists() or p.is_symlink() for p in protected):
        raise SystemExit('tag/output exists; choose a new version before writing any facts or media')
    source_visuals = {'path':cfg['visuals'],'sha256':sha(cfg['visuals'])}
    materialize_visual_paths(cfg,P,args.tag,args.config.parent)
    for L, voice in cfg.get('voice_inputs',{}).items():
        result = subprocess.run([str(engine/'scripts/bin/audio_probe'),voice['audio']],capture_output=True,text=True)
        if result.returncode:
            raise SystemExit('voice decoder failed before map rendering: '+L)
        measured = json.loads(result.stdout)
        if measured.get('error') or measured.get('peak_db',-120)<=-100 or not measured.get('segments'):
            raise SystemExit('voice is silent/unreadable in this decoder context: '+L+'; verify native decoder execution before proceeding')
        target = P/'area'/f'{L}_{args.tag}_voice_probe.json'
        if target.exists():
            raise SystemExit('voice probe tag exists; choose a new tag')
        target.write_text(json.dumps(measured,ensure_ascii=False,indent=2))
    f = contextual_facts(A, cfg); pack = load(cfg['pack']); brand = load(cfg['brand'])
    discrepancy = regional_features.route_discrepancies(f,evidence)
    if discrepancy and cfg.get('map_route_policy','osm') == 'osm':
        raise SystemExit('material OSM/Naver route difference: '+', '.join(discrepancy)+'; verify coordinates/network, or select observed_labels_no_geometry with complete navigation evidence')
    asof = max(dt.datetime.fromisoformat(x['checked_at']).date() for x in evidence['sources'] if x['kind'] == 'official_live')
    for L in cfg['langs']:
        pack[L]['date_label'] = asof.strftime('%b %d, %Y') if L == 'EN' else asof.strftime('%Y/%m/%d')
        pack[L]['kicker_date'] = asof.strftime('%b %Y').upper() if L == 'EN' else asof.strftime('%Y.%m')
    # Compare exits, never substitute Naver distances into OSM line geometry.
    by = {b['id']: b for b in evidence['branches']}
    comparisons = []
    for b in f['branches']:
        r = by[b['id']]['naver_walk']
        comparisons.append({'id': b['id'], 'osm_exit': b['near_exit'], 'osm_metres': b['walk']['metres'],
                            'naver_exit': r['exit'], 'naver_metres': r['metres'],
                            'display_policy':cfg.get('map_route_policy','osm'),
                            'material_discrepancy':b['id'] in discrepancy,
                            'geometry': 'not drawn; provider numbers separate from OSM base map' if cfg.get('map_route_policy')=='observed_labels_no_geometry' else 'OSM walking network; approximate until exact filmed correspondence is established'})
        if str(b['near_exit']) != str(r['exit']):
            raise SystemExit('nearest exit disagreement; review before rendering: ' + b['id'])
    (P / 'area' / ('facts_' + args.tag + '.json')).write_text(json.dumps(f, ensure_ascii=False, indent=2))
    (P / 'area' / ('facts_' + args.tag + '.md')).write_text(facts_report(A, f, cfg))
    (P / 'area' / ('map_comparison_' + args.tag + '.json')).write_text(json.dumps(comparisons, ensure_ascii=False, indent=2))
    # Optional picture-review timing, distinct from measured voice timing.
    starts, dur = A.sections(f, cfg.get('picture_timing'))
    if dur > 35:
        raise SystemExit('this adapter currently uses the shared 35-second build limit')
    A.FOOT_MAX = 1.4  # retain information-card reading time before a brief recognition clip
    # Hours here are the official storage-service window, not the partner shop's business hours.
    for L, lab in [('TW', '寄存時段 '), ('JA', 'お預かり '), ('EN', 'Storage ' )]:
        A.LANG[L]['hours'] = lambda h, daily=False, prefix=lab: prefix + h

    if args.command == 'produce' and any((root / n).exists() or (root / n).is_symlink() for n in names):
        raise SystemExit('draft exists; use a new tag; no overwrite')
    receipt = {'config': str(args.config.resolve()), 'evidence_sha256': sha(cfg['evidence']), 'tag': args.tag,
               'inputs_sha256': {k: sha(cfg[k]) for k in ('db', 'pack', 'visuals', 'osm', 'brand', 'evidence')},
               'source_visuals':source_visuals, 'mode': 'area-discovery', 'timing': 'measured Vrew voice' if cfg.get('voice_inputs') else 'picture review; no new narration generated',
               'voice_inputs_sha256': {L:{k:sha(v) for k,v in files.items() if k in ('audio','timing','plan','srt','alignment')} for L,files in cfg.get('voice_inputs',{}).items()}, 'versions': []}
    for L, name in zip(cfg['langs'], names):
        voice_input = cfg.get('voice_inputs', {}).get(L)
        if voice_input:
            starts, dur = A.sections(f, load(voice_input['timing']))
            if dur > 35:
                raise SystemExit('measured voice exceeds 35 seconds; shorten/regenerate, never speed up')
        scene = A.scene(f, cfg, pack, L, starts, dur, brand)
        # Attribution is carried in the actual rendered scene, not just a report.
        scene['layers'].append({'type': 'label', 'sx': 540, 'sy': 1515, 'text': {'TW':f'路線／距離：OSM估算 · 官網資訊 {asof.month}/{asof.day}官網核對', 'JA':f'経路・距離はOSM推計 · 公式情報{asof.month}/{asof.day}確認', 'EN':f'Routes: OSM estimates · info checked {asof.strftime("%b %d")}'}[L], 'size': 23, 'font': A.LANG[L]['reg'], 'color':'#6B6B6B', 'in': starts[1], 'out': starts[-1], 'fade':0.2})
        scene_path = P / 'render' / f'{L}_{args.tag}_scene.json'
        if scene_path.exists():
            raise SystemExit('scene tag exists; choose a new tag')
        mp4 = P / 'render' / f'{L}_{args.tag}_map.mp4'
        # Construct specs and inspect all baked/editable words BEFORE expensive rendering.
        out = A.spec(f, cfg, pack, L, str(mp4), starts, dur, brand)
        apply_context(A, scene, out, f, cfg, pack, L, starts)
        texts = public_copy(scene, out)
        scene_path.write_text(json.dumps(scene, ensure_ascii=False))
        allowed_hours = [business_hours_text(b['hours'],L) for b in f['branches']] if cfg.get('show_official_business_hours') else []
        copy_errors = service_copy_errors(texts, allowed_hours)
        if copy_errors:
            raise SystemExit('\n'.join(copy_errors))
        if args.command == 'stills':
            A.M.stills(scene, [s + 1.2 for s in starts], str(P / 'review' / f'{args.tag}_{L}_still'))
            continue
        if mp4.exists():
            raise SystemExit('render exists; choose a new tag')
        render_result = subprocess.run([str(engine / 'scripts/bin/map_render'), str(scene_path), str(mp4)], capture_output=True, text=True)
        if render_result.returncode or not mp4.is_file() or mp4.stat().st_size == 0:
            failure = {'renderer_exit': render_result.returncode, 'stdout':render_result.stdout[-2000:], 'stderr':render_result.stderr[-2000:], 'stage':'native map render; no automatic permission changes'}
            (P / 'review' / f'{L}_{args.tag}_render_failure.json').write_text(json.dumps(failure, indent=2))
            raise SystemExit('native map rendering failed; inspect failure record: ' + str(failure))
        out['production_notes'] = ['Editorial Mode B area guide; no single-store route sequence.',
                                   'Official live + Naver live identity/candidate cross-check; OSM geometry and estimates explicitly labeled.',
                                   'Picture-review draft; no paid TTS or new audio generation.']
        out['design_overrides']['pacing'] = 'Editorial information cards; picture-review timings, not voice-derived.'
        sp = P / 'specs' / f'{L}_{args.tag}.json'
        if sp.exists():
            raise SystemExit('spec exists; choose a new tag')
        sp.write_text(json.dumps(out, ensure_ascii=False, indent=2))
        if voice_input:
            out['subtitle_style']['y'] = cfg.get('voice_subtitle_y', -0.526)
            sp.write_text(json.dumps(out,ensure_ascii=False,indent=2))
            fitted = P / 'specs' / f'{L}_{args.tag}_voicefit.json'
            placed = P / 'specs' / f'{L}_{args.tag}_voiced.json'
            for target in (fitted,placed):
                if target.exists():
                    raise SystemExit('voice spec exists; choose a new additive tag')
            for script, argv in [('voice_fit.py', [str(sp),voice_input['plan'],voice_input['audio'],str(fitted),'--srt',voice_input['srt'],'--lang',A.CODE[L]]),
                                 ('voice_timing.py', ['--place',str(fitted),voice_input['timing'],str(placed)])]:
                result = subprocess.run([sys.executable,'-I',str(engine/'scripts'/script),*argv],capture_output=True,text=True)
                (P/'review'/f'{L}_{args.tag}_{script}.log').write_text(result.stdout+result.stderr)
                if result.returncode:
                    raise SystemExit('measured voice placement failed: '+result.stdout[-1500:]+result.stderr[-500:])
            out = load(placed)
            end_start = starts[-1]
            out['texts'] = [x for x in out['texts'] if x.get('layout')=='fixed' or x.get('at',0)<end_start-0.05]
            if cfg.get('deduplicate_branch_subtitles'):
                out['texts'] = [x for x in out['texts'] if x.get('layout')=='fixed' or not starts[2]-0.05 <= x.get('at',0) < starts[2+len(f['branches'])]-0.05]
            if cfg.get('deduplicate_cover_subtitle'):
                out['texts'] = [x for x in out['texts'] if x.get('layout')=='fixed' or x.get('at',0)>=starts[1]-0.05]
            for text in out['texts']:
                if text.get('layout') != 'fixed':
                    text['text'] = A.wrap_balanced(text['text'],A.CODE[L])
                    flat = text['text'].replace('\n','')
                    override = cfg.get('subtitle_linebreaks',{}).get(L,{}).get(flat)
                    if override is not None:
                        if override.replace('\n','') != flat:
                            raise SystemExit('subtitle line-break override changes spoken content')
                        text['text'] = override
            out['production_notes'] = ['Project-scoped visual sources; shop hours are distinct from airport delivery cutoffs.',
                                       'Measured narration and reading holds; no audio speed-up. Speech generation occurs outside this script.',
                                       'OSM geometry/estimates; no continuous filmed-walk verification.']
            out['design_overrides']['pacing'] = 'Sections derived from measured Vrew voice with explicit reading holds.'
            placed.write_text(json.dumps(out,ensure_ascii=False,indent=2))
            sp = placed
            texts = public_copy(scene,out)
        # Publish-copy packet includes map-baked words too, so semantic review cannot miss them.
        (P / 'review' / f'{L}_{args.tag}_public_copy.json').write_text(json.dumps(texts, ensure_ascii=False, indent=2))
        row = {'lang': L, 'name': name, 'spec': str(sp), 'duration':dur, 'measured_voice':bool(voice_input), 'layout_review':scene.get('comparison_review',[]), 'steps': []}; receipt['versions'].append(row)
        for script, argv in [('build.py', [str(root / cfg['base']), str(root / name), str(sp)]),
                             ('check.py', [str(root / name)]),
                             ('qa.py', [str(root / name), A.CODE[L], '--no-loop', '--spec', str(sp)])]:
            r = subprocess.run([sys.executable, '-I', str(engine / 'scripts' / script), *argv], capture_output=True, text=True)
            row['steps'].append({'script': script, 'exit': r.returncode, 'stdout': r.stdout[-5000:], 'stderr':r.stderr[-1200:]})
            (P / 'area' / f'build_receipt_{args.tag}.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2))
            print(L, script, r.returncode, flush=True)
            if r.returncode:
                raise SystemExit(r.stdout[-3000:] + r.stderr[-1200:])
    print(json.dumps({'status': 'stills' if args.command == 'stills' else 'built', 'names':names, 'duration':dur}))
    return 0


if __name__ == '__main__':
    sys.exit(main())
