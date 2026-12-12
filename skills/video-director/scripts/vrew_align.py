#!/usr/bin/env python3
"""Align merged Vrew cues using exported word times and real decoded pauses, never character ratios.

vrew_align.py <new-project.vrew> <raw.srt> <rows.json> <audio> <new.rows.srt>
Writes the new SRT and <new.rows.srt>.alignment.json; refuses existing outputs.
Word timings are tool-supplied evidence, not subjective listening or independent ASR.
"""
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import zipfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from srt_split import norm, parse_srt, ts


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def vrew_words(path):
    with zipfile.ZipFile(path) as project:
        data=json.loads(project.read('project.json'))
    words=[];clock=0.0
    for clip in data['transcript']['clips']:
        for word in clip['words']:
            if word.get('playbackRate',1)!=1 or clip.get('playbackRate',1)!=1:
                raise ValueError('edited playback rate requires manual review')
            duration=word['duration']
            if type(duration) not in (int,float) or not math.isfinite(duration) or duration<0:
                raise ValueError('invalid Vrew word duration')
            if word.get('type')==0 and norm(word.get('text','')):
                words.append(dict(text=word['text'],start=clock,end=clock+duration))
            clock+=duration
    return words,clock


def align(cues, rows, words, segments, max_drift=.8):
    if not cues or not rows or not words or not segments:
        raise ValueError('missing cues, words or real speech segments')
    expected=''.join(norm(r) for r in rows)
    if not expected or expected!=''.join(norm(c[2]) for c in cues) or expected!=''.join(norm(w['text']) for w in words):
        raise ValueError('Vrew words/raw SRT/script differ; do not infer a boundary')
    if not all(math.isfinite(x) and x>=0 for c in cues for x in c[:2]) or any(a>=b for a,b,_ in cues):
        raise ValueError('invalid raw SRT timing')
    if any(cues[i][1]>cues[i+1][0]+.001 for i in range(len(cues)-1)):
        raise ValueError('overlapping raw cues')
    for i,(a,b) in enumerate(segments):
        if not (math.isfinite(a) and math.isfinite(b) and 0<=a<b) or i and a<segments[i-1][1]:
            raise ValueError('invalid audio speech segments')
    word_offsets={}; pos=0
    for word in words:
        word_offsets[pos]=word['start'];pos+=len(norm(word['text']))
    cue_offsets={};pos=0
    for i,cue in enumerate(cues[:-1]):
        pos+=len(norm(cue[2]));cue_offsets[pos]=(cue[1],cues[i+1][0])
    gaps=[(a[1],b[0]) for a,b in zip(segments,segments[1:]) if b[0]-a[1]>=.12]
    result=[];audit=[];start=cues[0][0];pos=0
    for i,row in enumerate(rows[:-1]):
        pos+=len(norm(row))
        if pos in cue_offsets:
            end,next_start=cue_offsets[pos];method='raw_cue_boundary';detail={}
        else:
            anchor=word_offsets.get(pos)
            if anchor is None:
                raise ValueError('row boundary falls inside one Vrew word; finer timing/manual review required')
            candidates=[g for g in gaps if start<(g[0]+g[1])/2<cues[-1][1] and -.10<=anchor-(g[0]+g[1])/2<=max_drift]
            if not candidates:
                raise ValueError('no real pause near exported word anchor; manual review required')
            gap=min(candidates,key=lambda g:abs(anchor-(g[0]+g[1])/2))
            end=next_start=round(sum(gap)/2,3);method='word_anchor_and_native_pause';detail=dict(word_start=anchor,silence=list(gap))
        if not start<end or next_start<end:
            raise ValueError('non-monotonic aligned rows')
        result.append((start,end,row));audit.append(dict(after_row=i,method=method,boundary=end,**detail));start=next_start
    if not start<cues[-1][1]: raise ValueError('last row has no duration')
    result.append((start,cues[-1][1],rows[-1]))
    return result,audit


def verify_audit(files, timing):
    """Verify source hashes and measured line source spans after optional reading holds."""
    from voice_timing import line_times, timing as calculate_timing
    audit=json.loads(Path(files['alignment']).read_text())
    if audit.get('method')!='vrew_words_and_native_pauses_v1': raise ValueError('unknown voice alignment audit')
    if audit['inputs']['audio']['sha256']!=sha(files['audio']): raise ValueError('alignment audio changed')
    for source in audit['inputs'].values():
        if sha(source['path'])!=source['sha256']: raise ValueError('alignment source changed')
    if sha(audit['output']['path'])!=audit['output']['sha256']:
        raise ValueError('aligned output changed')
    rows=audit['rows']
    if [(r['start'],r['end'],norm(r['text'])) for r in rows] != [(a,b,norm(t)) for a,b,t in parse_srt(Path(audit['output']['path']).read_text())]:
        raise ValueError('alignment receipt/output differ')
    cues=[(r['start'],r['end'],r['text']) for r in rows]
    spans=line_times(timing['lines'],cues)
    for line,(a,b) in zip(timing['lines'],spans):
        if abs(line.get('src',-1)-a)>.01 or abs(line.get('src_end',-1)-b)>.01:
            raise ValueError('measured voice source span differs from alignment audit')
    params=timing.get('parameters',{})
    if set(params)-{'first_min','tail','min_section','max_sec'}: raise ValueError('unknown timing parameters')
    hold={int(k):v for k,v in timing.get('hold',{}).items()}
    if any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in hold.values()):
        raise ValueError('invalid reading hold')
    lines=[dict(text=l['text'],shots=[l['section'],l['section']]) for l in timing['lines']]
    expected=calculate_timing(lines,cues,lead=timing.get('lead',.15),hold=hold,**params)
    if len(expected['starts'])!=len(timing['starts']) or any(abs(a-b)>.005 for a,b in zip(expected['starts'],timing['starts'])) or abs(expected['dur']-timing['dur'])>.005:
        raise ValueError('map section clock differs from measured voice alignment')
    for actual,wanted in zip(timing['lines'],expected['lines']):
        if any(abs(actual[k]-wanted[k])>.005 for k in ('start','end')):
            raise ValueError('target voice placement differs from source plus documented holds')
    return True


def main(argv=None):
    argv=sys.argv[1:] if argv is None else argv
    if len(argv)!=5: raise SystemExit(__doc__)
    project,raw_srt,rows_file,audio,out=map(lambda p:Path(p).expanduser().resolve(),argv)
    receipt=Path(str(out)+'.alignment.json')
    if out.exists() or receipt.exists(): raise SystemExit('output exists; choose a new version')
    words,duration=vrew_words(project)
    probe=subprocess.run([str(Path(__file__).resolve().parent/'bin/audio_probe'),str(audio),'--min-gap','.08','--thr','-45'],capture_output=True,text=True,check=True)
    measured=json.loads(probe.stdout)
    if not measured.get('segments') or measured.get('peak_db',-120)<=-100 or abs(measured['duration']-duration)>.3:
        raise ValueError('silent/unreadable or Vrew timeline/audio duration mismatch')
    rows=[r['text'] for r in json.loads(rows_file.read_text())]
    cut,changes=align(parse_srt(raw_srt.read_text(encoding='utf-8-sig')),rows,words,measured['segments'])
    data=dict(method='vrew_words_and_native_pauses_v1',inputs={key:dict(path=str(p),sha256=sha(p)) for key,p in [('project',project),('raw_srt',raw_srt),('rows',rows_file),('audio',audio)]},
              rows=[dict(start=a,end=b,text=t) for a,b,t in cut],boundaries=changes,
              scope='Tool word clocks cross-checked with decoded pauses; no subjective pronunciation claim.')
    with out.open('x') as f:
        f.write(''.join(f'{i}\n{ts(a)} --> {ts(b)}\n{t}\n\n' for i,(a,b,t) in enumerate(cut,1)))
    data['output']=dict(path=str(out),sha256=sha(out))
    with receipt.open('x') as f: json.dump(data,f,ensure_ascii=False,indent=2)
    print(json.dumps(dict(rows=len(cut),audit=str(receipt),boundaries=changes),ensure_ascii=False))


if __name__=='__main__': main()
