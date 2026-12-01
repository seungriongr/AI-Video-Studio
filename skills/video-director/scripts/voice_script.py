#!/usr/bin/env python3
"""Narration + spec -> consistent timed SRT, TXT and JSON for Vrew.
Usage: python3 -I voice_script.py <spec.json> <narration.json> <out_prefix>
Splits >3s windows at natural punctuation when possible, otherwise fails for rewrite.
Timing is estimated, not measured TTS; verify the actual voice in Vrew.
"""
import json, math, re, sys
from pathlib import Path

RATES={'zh-TW':6.5,'ja':8.5,'en':3.0}   # brisk short-video pace (user 2026-12-01: 5.5/7/2.6 sounded too slow)

def units(text,lang):
    # English words; CJK characters plus a conservative estimate for Latin sign names.
    words=len(re.findall(r"[A-Za-z0-9]+(?:['’\-][A-Za-z0-9]+)*",text))
    cjk=len(re.findall(r'[\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff\uac00-\ud7af]',text))
    return max(1, words+cjk if lang=='en' else 2*words+cjk)

def split_rows(text,start,end,lang,cps):
    if units(text,lang)/cps>end-start+1e-9: raise ValueError('speech exceeds window')
    if end-start<=3.0: return [(start,end,text)]
    # Only split at punctuation, not inside a place name or an arbitrary CJK word.
    parts=[p.strip() for p in re.split(r'(?<=[。！？；，、：])\s*|(?<=[.!?;,:])\s+',text) if p.strip()]
    if len(parts)<2: raise ValueError('window >3s with no safe clause boundary; shorten or rewrite into short clauses')
    weights=[units(p,lang) for p in parts]; dur=end-start
    # each clause gets its speaking time (min 0.5s), then spare time is shared out up to 3s per clip;
    # whatever is left becomes a silent tail after the last clip (better than one >3s clip).
    need=[max(0.5,w/cps) for w in weights]
    if any(x>3.0+1e-9 for x in need): raise ValueError('a clause needs >3s to speak; rewrite into shorter clauses')
    if sum(need)>dur+1e-9: raise ValueError('split speech exceeds window')
    alloc=need[:]; spare=dur-sum(need)
    for _ in range(len(alloc)):
        room=[i for i,x in enumerate(alloc) if x<3.0-1e-9]
        if spare<=1e-9 or not room: break
        tw=sum(weights[i] for i in room)
        for i in room:
            add=min(spare*weights[i]/tw,3.0-alloc[i]); alloc[i]+=add
        spare=dur-sum(alloc)
    rows=[]; t=start
    for p,a in zip(parts,alloc):
        rows.append((t,t+a,p)); t+=a
    return rows

def make_rows(s,n):
    lang=n['lang']; cps=n.get('chars_per_sec',RATES[lang])
    if type(cps) not in (int,float) or not math.isfinite(cps) or not 0<cps<=RATES[lang]: raise ValueError('invalid speech rate (may lower, not exceed default)')
    starts=[]; total=0.0
    for sh in s['shots']:
        d=sh['dur']
        if type(d) not in (int,float) or not math.isfinite(d) or d<=0: raise ValueError('invalid shot duration')
        starts.append(total); total+=d
    if not 0<total<=35+1e-9: raise ValueError('video must be >0 and <=35s')
    rows=[]; last=0.0
    for i,ln in enumerate(n['lines']):
        a,b=ln['shots']; lead=ln.get('lead',0.2); text=ln['text']
        if type(a) is not int or type(b) is not int or not 0<=a<=b<len(starts): raise ValueError(f'line {i}: invalid shots')
        if type(lead) not in (int,float) or not math.isfinite(lead) or lead<0: raise ValueError(f'line {i}: invalid lead')
        if not isinstance(text,str) or not text.strip(): raise ValueError(f'line {i}: empty text')
        st=starts[a]+lead; en=starts[b]+s['shots'][b]['dur']-0.1
        if st<last-1e-9 or en<=st or en>total+1e-9: raise ValueError(f'line {i}: invalid or overlapping time window')
        try: rows.extend(split_rows(text.strip(),st,en,lang,cps))
        except ValueError as e: raise ValueError(f'line {i}: {e}: {text}') from e
        last=en
    if not rows: raise ValueError('no narration rows')
    return total,rows

def srt_time(ms):
    sec,ms=divmod(ms,1000); minute,sec=divmod(sec,60); hour,minute=divmod(minute,60)
    return f'{hour:02d}:{minute:02d}:{sec:02d},{ms:03d}'

def main():
    try:
        spec,nar,out=sys.argv[1:4]
        s=json.loads(Path(spec).read_text()); n=json.loads(Path(nar).read_text()); total,raw=make_rows(s,n)
        rows=[(round(st*1000),round(en*1000),tx) for st,en,tx in raw]
        Path(out+'.srt').write_text(''.join(f'{i}\n{srt_time(st)} --> {srt_time(en)}\n{tx}\n\n' for i,(st,en,tx) in enumerate(rows,1)),encoding='utf-8')
        Path(out+'.txt').write_text('\n'.join(tx for _,_,tx in rows)+'\n',encoding='utf-8')
        Path(out+'.json').write_text(json.dumps([{'start':st/1000,'end':en/1000,'text':tx} for st,en,tx in rows],ensure_ascii=False,indent=1),encoding='utf-8')
    except (OSError,ValueError,KeyError,TypeError,IndexError) as e: print('FAIL: '+str(e)); return 1
    print(f'OK {len(rows)} lines, video {total:.1f}s -> {out}.srt/.txt/.json'); return 0
if __name__=='__main__': raise SystemExit(main())
