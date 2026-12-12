"""Evidence-backed provider labels, storage comparison and secondary map landmarks."""
import math


def positive(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def evidence_errors(cfg, evidence):
    errors = []
    policy = cfg.get('map_route_policy', 'osm')
    if policy not in ('osm', 'observed_labels_no_geometry'):
        errors.append('unsupported map_route_policy')
    if policy == 'observed_labels_no_geometry':
        rows = {r['id']: r for r in evidence.get('branches', [])}
        for b in cfg['branches']:
            walk = rows.get(b['id'], {}).get('naver_walk', {})
            if walk.get('mode') != 'walk' or not positive(walk.get('metres')) or not positive(walk.get('minutes')):
                errors.append('observed route needs positive finite navigation metres/minutes: ' + b['id'])
            groups = [g for g in cfg.get('station_contexts', []) if b['id'] in g['branch_ids']]
            if groups and str(walk.get('exit')) != str(groups[0].get('verified_access_exit', walk.get('exit'))):
                errors.append('observed route exit differs from selected station context: ' + b['id'])
    sources = {s['id']: s for s in evidence.get('sources', [])}
    records = {r['id']: r for r in evidence.get('landmarks', [])}
    seen = set()
    for landmark in cfg.get('landmarks', []):
        key = landmark.get('id')
        record = records.get(key, {})
        if not key or key in seen:
            errors.append('missing/duplicate landmark id')
        seen.add(key)
        if landmark.get('kind') not in ('hotel', 'mall', 'attraction'):
            errors.append('unsupported landmark kind: ' + str(key))
        if landmark.get('osm_type') not in ('node', 'way') or type(landmark.get('osm_id')) is not int:
            errors.append('landmark requires an OSM node/way identity: ' + str(key))
        if any(not landmark.get('name', {}).get(L) for L in cfg['langs']):
            errors.append('landmark missing localized name: ' + str(key))
        if not set(landmark.get('visible', ['overview', 'chooser'])) <= {'overview', 'chooser'}:
            errors.append('landmarks may only occupy overview/chooser windows: ' + str(key))
        if record.get('identity') != 'matched_name_and_address' or not record.get('name_ko') or not record.get('address'):
            errors.append('landmark identity/address not verified: ' + str(key))
        if sources.get(record.get('source'), {}).get('kind') != 'landmark_live':
            errors.append('missing current landmark source: ' + str(key))
    return errors


def route_discrepancies(facts, evidence):
    rows = {r['id']: r for r in evidence['branches']}
    result = []
    for b in facts['branches']:
        n = rows[b['id']]['naver_walk'].get('metres')
        o = b['walk']['metres']
        if positive(n) and abs(o-n) > max(150, n*.75):
            result.append(b['id'])
    return result


def route_labels(A, scene, facts, cfg, pack, lang):
    if cfg.get('map_route_policy') != 'observed_labels_no_geometry':
        return
    evidence = A.load(cfg['evidence'])
    walks = {b['id']: b['naver_walk'] for b in evidence['branches']}
    scene['layers'] = [x for x in scene['layers'] if x.get('type') not in ('route', 'glow') and x.get('text') != pack[lang]['cover_note']]
    for layer in scene['layers']:
        if layer.get('type') == 'label' and layer.get('sy') == 1515:
            layer['text'] = {'TW':'底圖：OSM · 步行：Naver導航', 'JA':'地図：OSM · 徒歩：Naver案内', 'EN':'Map: OSM · walk: Naver navigation'}[lang] + ' · ' + pack[lang]['date_label']
        if layer.get('type') != 'card':
            continue
        for b in facts['branches']:
            rows = layer.get('rows', [])
            i = next((i for i,r in enumerate(rows) if r.get('text','').startswith(b['g']+'   ')), None)
            if i is None:
                continue
            w = walks[b['id']]
            if str(w['exit']) != str(b['near_exit']):
                raise ValueError('provider route exit mismatch: ' + b['id'])
            station = b.get('station_context', cfg['station'])['name'][lang]
            suffix = {'TW':f"{w['exit']}號出口 · Naver {w['metres']:g}m／約{w['minutes']:g}分鐘",
                      'JA':f"{w['exit']}番出口 · Naver {w['metres']:g}m／約{w['minutes']:g}分",
                      'EN':f"Exit {w['exit']} · Naver {w['metres']:g}m / ~{w['minutes']:g}min"}[lang]
            rows[i+2].update(text=station+' · '+suffix, size=A.fit_px(station+' · '+suffix,36,860))


def storage_chooser(A, scene, facts, cfg, pack, lang, starts):
    """Keep service windows (including ties) when station context rewrites the chooser."""
    if cfg.get('service','storage') != 'storage' or not cfg.get('station_contexts'):
        return
    groups = {}
    for b in facts['branches']:
        groups.setdefault((b['hours']['open'],b['hours']['close']), []).append(b['g'])
    for layer in scene['layers']:
        rows = layer.get('rows', [])
        if layer.get('type') != 'card' or not rows or rows[0].get('text') != pack[lang]['pick_t']:
            continue
        for (opening,closing), glyphs in groups.items():
            label = ' / '.join(glyphs) + '  ' + opening+'–'+closing
            early = set(glyphs) <= set(facts['early'])
            late = set(glyphs) <= set(facts['late'])
            terms = {'TW':('早寄','晚取'),'JA':('朝の預入','夜の受取'),'EN':('early drop-off','late pickup')}[lang]
            extra = [terms[0]] if early else []
            if late: extra.append(terms[1])
            if extra: label += '  '+ ' · '.join(extra)
            rows.append(dict(text=label,size=A.fit_px(label,34,860),font=A.LANG[lang]['font'],color='#141414',gap=.45))
        height = math.ceil(2*layer.get('pad',30)+sum(r.get('size',36)*(.9+r.get('gap',.55)) for r in rows))
        layer['h'] = max(layer.get('h',0),height)
        # Screen-space normalized subtitle y maps to this pixel baseline.
        caption_top = 1920*(1-cfg.get('voice_subtitle_y',-.49))/2 - 80
        bottom = min(1495,caption_top-28) if cfg.get('voice_inputs') else 1495
        previous = layer.get('sy',900)
        layer['sy'] = min(previous, math.floor(bottom-layer['h']))
        if layer['sy'] < 650:
            raise ValueError('chooser cannot fit above caption band; shorten labels/split chapter')
        delta = layer['sy']-previous
        for badge in scene['layers']:
            if badge.get('type')=='label' and badge.get('text')==pack[lang]['shot']:
                badge['sy'] += delta


def landmark_point(landmark, osm):
    lookup = {(e['type'],e['id']):e for e in osm['elements']}
    e = lookup.get((landmark['osm_type'],landmark['osm_id']))
    if not e or not e.get('tags',{}).get('name'):
        raise ValueError('landmark missing named OSM feature: '+landmark['id'])
    if e['type']=='node':
        return (e['lat'],e['lon']),e
    ids = list(dict.fromkeys(e.get('nodes',[])))
    nodes = [lookup.get(('node',i)) for i in ids]
    if not nodes or any(n is None for n in nodes):
        raise ValueError('landmark way has missing geometry: '+landmark['id'])
    return (sum(n['lat'] for n in nodes)/len(nodes),sum(n['lon'] for n in nodes)/len(nodes)),e


def camera_at(scene, t):
    keys = sorted(scene['camera'],key=lambda k:k['t'])
    for a,b in zip(keys,keys[1:]):
        if a['t']<=t<=b['t']:
            u=max(0,min(1,(t-a['t'])/max(.001,b['t']-a['t'])))
            kind=b.get('ease','inout')
            if kind=='out': u=1-(1-u)**3
            elif kind=='in': u=u**3
            elif kind=='back': u=1+2.70158*(u-1)**3+1.70158*(u-1)**2
            elif kind!='linear': u=4*u**3 if u<.5 else 1-(-2*u+2)**3/2
            return (a['x']+(b['x']-a['x'])*u,a['y']+(b['y']-a['y'])*u,math.exp(math.log(a['mpp'])*(1-u)+math.log(b['mpp'])*u),a.get('rot',0)+(b.get('rot',0)-a.get('rot',0))*u)
    k=keys[0] if t<keys[0]['t'] else keys[-1]
    return k['x'],k['y'],k['mpp'],k.get('rot',0)


def overlaps(a,b):
    return a[0]<b[2] and a[2]>b[0] and a[1]<b[3] and a[3]>b[1]


def landmarks(A, scene, facts, cfg, lang, starts):
    if not cfg.get('landmarks'): return
    osm=A.load(cfg['osm']); evidence=A.load(cfg['evidence'])
    records={r['id']:r for r in evidence.get('landmarks',[])}
    proj=A.M.Proj(facts['station']['lat'],facts['station']['lon'])
    choices=sorted(cfg['landmarks'],key=lambda p:(-p.get('priority',0),p['id']))
    limit=cfg.get('landmark_limit',3)
    if type(limit) is not int or not 1<=limit<=5: raise ValueError('landmark_limit must be 1..5')
    candidates=[]
    for item in choices:
        point,feature=landmark_point(item,osm)
        names={v for k,v in feature['tags'].items() if k=='name' or k.startswith('name:')}
        record=records[item['id']]
        if not (names & set([record['name_ko']]+record.get('osm_name_aliases',[]))):
            raise ValueError('landmark OSM/source name mismatch: '+item['id'])
        if min(A.geo.hav(point,(b['lat'],b['lon'])) for b in facts['branches'])>cfg.get('landmark_radius_m',1200):
            raise ValueError('landmark outside regional branch cluster: '+item['id'])
        candidates.append((item,proj(*point)))
    scene['landmark_review'] = []
    windows={'overview':(starts[1]+.8,starts[2]-.4),'chooser':(starts[-2]+.8,starts[-1]-.4)}
    for window,(begin,end) in windows.items():
        if end-begin<.5: continue
        times=[begin+.2,(begin+end)/2,end-.2]
        def screen(x,y,t):
            cx,cy,mpp,rot=camera_at(scene,t);r=math.radians(rot)
            return (540+((x-cx)*math.cos(r)-(y-cy)*math.sin(r))/mpp,960+((x-cx)*math.sin(r)+(y-cy)*math.cos(r))/mpp)
        used=[[] for _ in times]
        for layer in scene['layers']:
            if layer.get('type') in ('pin','badge','label') and 'x' in layer and layer.get('in',0)<end and layer.get('out',float('inf'))>begin:
                size=layer.get('size',36)
                width=max(100,sum(size if ord(c)>255 else size*.62 for c in layer.get('text',''))+40)
                for i,t in enumerate(times):
                    x,y=screen(layer['x'],layer['y'],t);x+=layer.get('dx',0);y+=layer.get('dy',0)
                    used[i].append((x-width/2-12,y-55,x+width/2+12,y+55))
        count=0
        for item,(x,y) in candidates:
            if window not in item.get('visible',['overview','chooser']):continue
            if count>=limit:break
            text=item['name'][lang]
            width=sum(24 if ord(c)>255 else 14 for c in text)+28
            selected=None
            offsets=[(dx,dy) for dy in [-160,-260,-360,-460,100,180,280] for dx in [0,-180,180,-320,320,-430,430]]
            for dx,dy in offsets:
                boxes=[]
                for i,t in enumerate(times):
                    px,py=screen(x,y,t)
                    box=(px+dx-width/2,py+dy-28,px+dx+width/2,py+dy+28)
                    if not (box[0]>=55 and box[2]<=1025 and box[1]>=300 and box[3]<=(750 if window=='chooser' else 1300)) or any(overlaps(box,b) for b in used[i]): break
                    # Keep leader lines off primary labels as well as the label rectangle.
                    if any(any(b[0]<px+dx*u<b[2] and b[1]<py+dy*u<b[3] for u in [.15,.3,.45,.6,.75,.9]) for b in used[i]): break
                    boxes.append(box)
                if len(boxes)==len(times):selected=(dx,dy,boxes);break
            if selected is None:
                scene['landmark_review'].append(dict(id=item['id'],window=window,status='omitted_crowded'));continue
            dx,dy,boxes=selected
            for i,box in enumerate(boxes):used[i].append(box)
            box=boxes[1];count+=1
            scene['layers'].append(dict(type='badge',x=x,y=y,dx=dx,dy=dy,text=text,size=24,font=A.LANG[lang]['reg'],fill='#607587',color='#FFFFFF',edge='#FFFFFF',radius=8,
                                        landmark_id=item['id'],landmark_kind=item['kind'],source_id=records[item['id']]['source'],osm_ref=f"{item['osm_type']}/{item['osm_id']}",
                                        **{'in':begin,'out':end,'fade':.2}))
            scene['landmark_review'].append(dict(id=item['id'],window=window,status='shown',label_box=list(box)))


def comparison_layout(A, scene, facts, cfg, pack, lang, starts):
    """Keep the regional chooser map and save prompt clear of its growing card."""
    if not cfg.get('station_contexts') or not scene.get('camera'):
        return
    cards=[x for x in scene['layers'] if x.get('type')=='card' and
           x.get('rows',[{}])[0].get('text')==pack[lang]['pick_t']]
    if not cards:
        return
    card=cards[0]
    top, bottom = 160, card['sy']-140
    if bottom<=top:
        raise ValueError('comparison map has no safe space above the chooser')
    proj=A.M.Proj(facts['station']['lat'],facts['station']['lon'])
    points=[proj(b['lat'],b['lon']) for b in facts['branches']]
    points += [proj(e['lat'],e['lon']) for e in facts['exits'].values()]
    xs,ys=zip(*points)
    mpp=max((max(xs)-min(xs))/740,(max(ys)-min(ys))/(bottom-top),.55)
    cx,cy=(min(xs)+max(xs))/2,(min(ys)+max(ys))/2
    scene['comparison_review'] = []
    branches=facts['branches']
    for i,b in enumerate(branches):
        for other in branches[i+1:]:
            x,y=proj(b['lat'],b['lon']);ox,oy=proj(other['lat'],other['lon'])
            distance=math.hypot(x-ox,y-oy)/mpp
            if distance<100:
                scene['comparison_review'].append(dict(status='crowded_primary_points',
                    branches=[b['g'],other['g']],distance_px=round(distance,1),
                    action='Review labels/pins; enlarge or split the comparison before finished approval.'))
    for camera in scene['camera']:
        if camera['t']>=starts[-2]+.5:
            camera.update(x=cx,y=cy-(960-(top+bottom)/2)*mpp,mpp=mpp)
    # Reserve a separate header column for the prompt, inside the white card.
    card['rows'][0]['size']=A.fit_px(card['rows'][0]['text'],card['rows'][0].get('size',58),640)
    for layer in scene['layers']:
        if layer.get('type')=='label' and layer.get('text')==pack[lang]['shot']:
            layer.update(sx=card.get('sx',60)+card['w']-46,sy=card['sy']+48,anchor='r',size=26)


def access_note(A, scene, cfg, lang, starts):
    """Optional localized warning, supplied only after current navigation review."""
    text=cfg.get('route_access_note',{}).get(lang)
    if text:
        scene['layers'].append(dict(type='label',sx=540,sy=450,text=text,size=28,
            font=A.LANG[lang]['reg'],color='#6B6B6B',bg='#FFFFFFE6',
            **{'in':starts[1]+.7,'out':starts[2]-.1,'fade':.2}))


def apply(A,scene,spec,facts,cfg,pack,lang,starts):
    route_labels(A,scene,facts,cfg,pack,lang)
    storage_chooser(A,scene,facts,cfg,pack,lang,starts)
    comparison_layout(A,scene,facts,cfg,pack,lang,starts)
    access_note(A,scene,cfg,lang,starts)
    landmarks(A,scene,facts,cfg,lang,starts)
