#!/usr/bin/env python3
"""Portable preflight for existing V2/V3 specs; no media access unless --files.
Usage: python3 -I validate_spec.py spec.json [--files]
"""
import argparse, json, math, os

def validate(s, files=False):
    errors = []
    def require(ok, msg):
        if not ok: errors.append(msg)
        return ok
    def num(v): return type(v) in (int, float) and math.isfinite(v)
    def integer(v): return type(v) is int
    def pos(v): return num(v) and v > 0
    def nonneg(v): return num(v) and v >= 0
    def obj(v, p): return require(isinstance(v, dict), p + ' must be an object')
    def seq(v, p): return require(isinstance(v, list), p + ' must be an array')
    def path(v): return isinstance(v, str) and bool(v.strip()) and os.path.isabs(v)
    if not obj(s, 'spec'): return errors
    cap = s.get('max_sec', 35)
    require(pos(cap) and cap <= 180, 'max_sec must be >0 and <=180 (default 35; set it per spec when the format needs more)')
    sources, shots, texts = (s.get(k) for k in ('sources', 'shots', 'texts'))
    if not all(seq(v, k) for v,k in ((sources,'sources'),(shots,'shots'),(texts,'texts'))): return errors
    require(bool(sources), 'sources cannot be empty'); require(bool(shots), 'shots cannot be empty')
    for i, a in enumerate(sources):
        p = f'sources[{i}]'
        if not obj(a,p): continue
        require(path(a.get('path')), p+'.path must be absolute')
        if files and path(a.get('path')): require(os.path.isfile(a['path']), p+'.path missing: '+a['path'])
        for k in ('durationUs','width','height'): require(integer(a.get(k)) and a[k]>0, p+'.'+k+' must be a positive integer')
    spans=[]; total=0
    for i, a in enumerate(shots):
        p=f'shots[{i}]'
        if not obj(a,p): spans.append(None); continue
        d, st, speed, f = a.get('dur'),a.get('src'),a.get('speed',1),a.get('file',0)
        ok = require(pos(d) and round(d*1e6)>0,p+'.dur must be positive')
        srcok = require(nonneg(st),p+'.src must be nonnegative')
        spok = require(pos(speed),p+'.speed must be positive')
        fok = require(integer(f) and 0<=f<len(sources),p+'.file out of range')
        if ok:
            dur=round(d*1e6); spans.append((total,total+dur)); total+=dur
            if srcok and spok and fok and isinstance(sources[f],dict) and pos(sources[f].get('durationUs')):
                require(round(st*1e6)+round(dur*speed)<=sources[f]['durationUs'],p+' exceeds source duration')
        else: spans.append(None)
        if 'volume' in a: require(nonneg(a['volume']),p+'.volume must be nonnegative')
        if 'transition_sec' in a: require(pos(a['transition_sec']),p+'.transition_sec must be positive')
    require(total>0 and total<=cap*1e6,f'timeline must be >0 and <={cap}s (max_sec)')
    if pos(cap): require(total<=cap*1e6,'timeline exceeds max_sec')
    def timing(a,p):
        modes=sum(k in a for k in ('shot','shots','at'))
        if not require(modes==1,p+' needs exactly one timing mode (shot/shots/at)'): return
        if 'shot' in a:
            i=a['shot']; require(integer(i) and 0<=i<len(spans),p+'.shot out of range')
        elif 'shots' in a:
            r=a['shots']; require(isinstance(r,list) and len(r)==2 and all(integer(i) for i in r) and 0<=r[0]<=r[1]<len(spans),p+'.shots invalid')
        else:
            st,d=a['at'],a.get('dur')
            require(nonneg(st) and pos(d) and round(d*1e6)>0 and round(st*1e6)+round(d*1e6)<=total,p+' explicit timing outside timeline')
    for k in ('texts','arrows','stickers'):
        arr=s.get(k,[])
        if not seq(arr,k): continue
        for i,a in enumerate(arr):
            p=f'{k}[{i}]'
            if not obj(a,p): continue
            timing(a,p)
            for key in ('x','y','rotation'):
                if key in a: require(num(a[key]),p+'.'+key+' must be finite')
            if 'scale' in a: require(pos(a['scale']),p+'.scale must be positive')
            if k=='texts':
                require(isinstance(a.get('text'),str) and bool(a['text'].strip()),p+'.text empty')
                require(integer(a.get('layer',0)) and a.get('layer',0)>=0,p+'.layer invalid')
                require(a.get('align','center') in ('left','center','right'),p+'.align invalid')
            elif k=='arrows': require(a.get('dir') in ('up','left','right'),p+'.dir invalid')
            else: require(isinstance(a.get('name'),str) and bool(a['name'].strip()),p+'.name missing')
    a=s.get('arrow',{})
    if obj(a,'arrow'):
        require(a.get('native','up') in ('up','left','right'),'arrow.native invalid')
        if 'scale' in a: require(pos(a['scale']),'arrow.scale must be positive')
    if s.get('sfx') is not None:
        a=s['sfx']
        if obj(a,'sfx'):
            require(path(a.get('path')),'sfx.path must be absolute')
            if files and path(a.get('path')): require(os.path.isfile(a['path']),'sfx.path missing')
            require(integer(a.get('durationUs')) and a['durationUs']>0,'sfx.durationUs invalid')
            require(nonneg(a.get('volume',0.35)) and a.get('volume',0.35)<=1,'sfx.volume invalid')
            for h in a.get('hits',[]):
                require(nonneg(h.get('at')) and nonneg(h.get('src')) and pos(h.get('dur')) and round((h['src']+h['dur'])*1e6)<=a['durationUs'],'sfx hit outside the sheet')
    if s.get('music') is not None:
        a=s['music']
        if obj(a,'music'):
            require(path(a.get('path')),'music.path must be absolute')
            if files and path(a.get('path')): require(os.path.isfile(a['path']),'music.path missing')
            require(integer(a.get('durationUs')) and a['durationUs']>0,'music.durationUs invalid')
            st=a.get('start',0)
            require(nonneg(st) and pos(a.get('durationUs')) and round(st*1e6)<a['durationUs'],'music.start outside audio')
            require(nonneg(a.get('volume',0.6)),'music.volume invalid')
            if s.get('voice') is not None: require(a.get('volume',0.6)<=0.35,'music.volume must be <=0.35 under a voice-over (ducking)')
    if s.get('voice') is not None:
        v=s['voice']
        if obj(v,'voice'):
            require(path(v.get('path')),'voice.path must be absolute')
            if files and path(v.get('path')): require(os.path.isfile(v['path']),'voice.path missing')
            vd=v.get('durationUs'); require(integer(vd) and vd>0,'voice.durationUs invalid')
            require(num(v.get('volume',1.0)) and 0<v.get('volume',1.0)<=2,'voice.volume must be >0 and <=2')
            segs=v.get('segments')
            if seq(segs,'voice.segments') and require(bool(segs),'voice.segments cannot be empty'):
                end=-1
                for i,g in enumerate(segs):
                    p=f'voice.segments[{i}]'
                    if not obj(g,p): continue
                    at,src,d=g.get('at'),g.get('src'),g.get('dur')
                    if not require(nonneg(at) and nonneg(src) and pos(d),p+' needs at>=0, src>=0, dur>0'): continue
                    require(round(at*1e6)>=end,p+' overlaps the previous voice segment')
                    require(round((at+d)*1e6)<=total,p+' ends after the video')
                    if integer(vd): require(round((src+d)*1e6)<=vd+1000,p+' outside the voice file')
                    end=round((at+d)*1e6)
    return errors

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('spec'); p.add_argument('--files',action='store_true'); args=p.parse_args()
    try:
        with open(args.spec,encoding='utf-8') as f: errors=validate(json.load(f),args.files)
    except (OSError,ValueError,TypeError,OverflowError) as e: errors=[str(e)]
    if errors: print('FAIL\n'+'\n'.join('- '+e for e in errors)); return 1
    print('OK spec preflight'); return 0
if __name__=='__main__': raise SystemExit(main())
