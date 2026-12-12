"""Service and station context for the shared Mode B engine (no upstream writes)."""
import copy
import math
import regional_features


def contextual_facts(A, cfg):
    groups = cfg.get('station_contexts')
    if not groups:
        return A.facts(cfg)
    merged = None
    output = []
    exit_owners = {}
    for group in groups:
        sub = copy.deepcopy(cfg)
        sub['station'] = group['station']
        sub['branches'] = [b for b in cfg['branches'] if b['id'] in group['branch_ids']]
        if not sub['branches']:
            raise ValueError('station context has no configured branches')
        facts = A.facts(sub)
        if merged is None:
            merged = {**facts, 'branches': [], 'exits': {}, 'best': {}}
        for branch in facts['branches']:
            branch['station_context'] = group['station']
            exit_id = group.get('verified_access_exit', branch['near_exit'])
            if exit_id not in facts['exits']:
                raise ValueError('verified access exit missing in OSM: ' + exit_id)
            if exit_id != branch['near_exit']:
                x = facts['exits'][exit_id]
                route = A.geo.Net(A.os.path.expanduser(cfg['osm'])).route((x['lat'], x['lon']), (branch['lat'], branch['lon']))
                if not route:
                    raise ValueError('no OSM route from verified access exit')
                branch['near_exit'] = exit_id
                branch['walk'] = {'metres':route['metres'], 'max_m':route['metres'], 'min':A.geo.minutes(route['metres']),
                                  'min_hi':A.geo.minutes(route['metres']), 'line':route['line']}
            branch['access_selection'] = 'Naver-checked access exit; not a global shortest-route claim'
            # The current upstream engine keys exits by number. Do not merge two
            # different stations' equal-number exits into one false map point.
            owner = exit_owners.get(exit_id)
            node = group['station']['osm_node']
            if owner is not None and owner != node:
                raise ValueError('same-number exits at different stations need separate regional chapters')
            exit_owners[exit_id] = node
            merged['exits'][exit_id] = facts['exits'][exit_id]
            output.append(branch)
    by = {b['id']: b for b in output}
    if len(by) != len(output):
        raise ValueError('branch assigned to multiple station contexts')
    if set(by) != {b['id'] for b in cfg['branches']}:
        raise ValueError('station contexts must cover every branch exactly once')
    for i, bc in enumerate(cfg['branches']):
        b = by[bc['id']]; b['g'] = A.GLYPH[i]
        merged['branches'].append(b)
        merged['best'].setdefault(b['near_exit'], []).append(b['g'])
    merged['station_contexts'] = groups
    merged['early'] = [b['g'] for b in merged['branches'] if b['hours']['open'] == min(x['hours']['open'] for x in merged['branches'])]
    merged['late'] = [b['g'] for b in merged['branches'] if b['hours']['close'] == max(x['hours']['close'] for x in merged['branches'])]
    merged['max_min'] = max(b['walk']['min_hi'] for b in merged['branches'])
    return merged


def apply_context(A, scene, spec, facts, cfg, pack, lang, starts):
    """Keep station names and service meaning in all data-baked cards."""
    delivery = cfg.get('service', 'storage') == 'airport_delivery'
    if not delivery and not cfg.get('station_contexts'):
        regional_features.apply(A,scene,spec,facts,cfg,pack,lang,starts)
        return
    font = A.LANG[lang]['font']; regular = A.LANG[lang]['reg']
    station_name = lambda b: b.get('station_context', cfg['station'])['name'][lang]
    # Explicit station labels in the overview; same number at another station is
    # never presented as a shared exit. Original primary station label remains.
    proj = A.M.Proj(facts['station']['lat'], facts['station']['lon'])
    nodes = {e['id']:e for e in A.load(cfg['osm'])['elements'] if e['type'] == 'node'}
    seen_stations = {cfg['station']['osm_node']}
    for group in cfg.get('station_contexts', []):
        station_id = group['station']['osm_node']
        if station_id in seen_stations: continue
        seen_stations.add(station_id)
        n = nodes[station_id]; x,y = proj(n['lat'], n['lon'])
        scene['layers'].append({'type':'label','x':x,'y':y,'dy':90,'text':group['station']['name'][lang],
                                'size':32,'font':font,'color':'#FFFFFF','bg':'#1F8F4E',
                                'in':starts[1]+0.4,'out':starts[2]+0.3,'fade':0.3})
    matched = set()
    for layer in scene['layers']:
        if layer.get('type') != 'card':
            continue
        rows = layer.get('rows', [])
        for b in facts['branches']:
            title_index = next((i for i, r in enumerate(rows) if r.get('text','').startswith(b['g'] + '   ')), None)
            if title_index is not None:
                if len(rows) <= title_index + 3:
                    raise ValueError('branch card lacks required rows: ' + b['id'])
                matched.add(b['id'])
                if b.get('station_context'):
                    rows[title_index + 2]['text'] = station_name(b) + ' · ' + rows[title_index + 2]['text']
                    rows[title_index + 2]['size'] = A.fit_px(rows[title_index + 2]['text'], 40, 860)
                if delivery:
                    rows[title_index + 3]['text'] = pack[lang]['handover_note']
                    rows[title_index + 3]['size'] = A.fit_px(rows[title_index + 3]['text'], 34, 860)
                    if cfg.get('show_official_business_hours'):
                        text = business_hours_text(b['hours'], lang)
                        rows.insert(title_index + 3, {'text':text, 'size':A.fit_px(text,34,860), 'font':regular, 'color':'#141414', 'gap':0.55})
                    # The shared photo card has a fixed height; extra service rows
                    # and EN address rows must fit the actual card, not its footer.
                    needed = 2 * layer.get('pad', 30) + sum(r.get('size',36) * (0.9 + r.get('gap',0.55)) for r in rows)
                    layer['h'] = max(layer.get('h',0), math.ceil(needed))
                    if layer.get('sy',0) + layer['h'] > 1495:
                        raise ValueError('branch card exceeds footer safe zone; shorten copy or revise layout')
                break
        if rows and rows[0].get('text') == pack[lang]['pick_t']:
            new = [rows[0]]
            for b in facts['branches']:
                name = cfg['branches'][A.GLYPH.index(b['g'])]['name'][lang]
                text = f"{station_name(b)} → {b['g']} {name}"
                new.append({'text':text,'size':A.fit_px(text,46 if lang!='EN' else 42,860),'font':font,'color':'#141414','gap':0.8})
            if delivery:
                for key in ('service_note', 'handover_note'):
                    text = pack[lang][key]
                    new.append({'text':text,'size':A.fit_px(text,34,860),'font':regular,'color':'#6B6B6B','gap':0.8})
            layer['rows'] = new
            layer['h'] = 176 + 72 * (len(new)-1)

    # Retain the complete storefront/sign/door instead of filling a wide slot
    # by cropping a small official image. Placement changes, source stays intact.
    assets = {a['file']: a for a in A.load(cfg['visuals'])['assets']}
    for layer in scene['layers']:
        asset = assets.get(layer.get('path')) if layer.get('type') == 'image' else None
        if asset and asset.get('preserve_full_storefront'):
            w,h = asset['width'],asset['height']
            factor = min(layer['w']/w, layer['h']/h)
            nw,nh = w*factor,h*factor
            layer['sx'] += (layer['w']-nw)/2
            layer['sy'] += (layer['h']-nh)/2
            layer.update(w=nw,h=nh,zoom=0.0,fx=0.5,fy=0.5)
    for index, branch in enumerate(facts['branches']):
        if any(a['branch'] == branch['id'] and 'photo_card' in a.get('uses',[]) for a in assets.values()):
            # Exit badge nudges are screen-space, so leave room above the
            # photo-card label even when the road itself fits the free map.
            t0, t1 = starts[2+index], starts[3+index]
            for camera in scene.get('camera',[]):
                if t0 + 0.5 <= camera['t'] < t1:
                    camera['y'] -= 80 * camera['mpp']
    if matched != {b['id'] for b in facts['branches']}:
        raise ValueError('not all branch service/station cards adapted')
    regional_features.apply(A,scene,spec,facts,cfg,pack,lang,starts)


def facts_report(A, facts, cfg):
    if not cfg.get('station_contexts') and cfg.get('service', 'storage') != 'airport_delivery':
        return A.facts_md(facts, cfg)
    lines = ['# Regional evidence facts', '', 'Service: ' + cfg.get('service', 'storage'),
             'Routes below are OSM estimates from Naver-checked exits; no global shortest-route or filmed-walk claim.',
             'Shop hours are not airport-delivery handover cutoffs; confirm cutoffs on the booking page.', '']
    for b in facts['branches']:
        station = b.get('station_context', cfg['station'])['name']['EN']
        lines.append(f"- {b['g']} {b['id']}: {station}, selected Exit {b['near_exit']}, OSM {b['walk']['metres']} m / ~{b['walk']['min']} min.")
    return '\n'.join(lines) + '\n'


def service_errors(cfg, db_rows, evidence_rows):
    errors = []
    service = cfg.get('service', 'storage')
    if service not in ('storage', 'airport_delivery'):
        return ['unsupported service: ' + str(service)]
    field = 'supports_delivery' if service == 'airport_delivery' else 'supports_storage'
    for bc in cfg['branches']:
        b = db_rows.get(bc['id'], {})
        observed = evidence_rows.get(bc['id'], {}).get('official_fields', {})
        if b.get(field) is False or observed.get(field) is False:
            errors.append('requested service unavailable: ' + bc['id'] + ':' + field)
        if service == 'airport_delivery' and (b.get(field) is not True or observed.get(field) is not True):
            errors.append('delivery service not confirmed: ' + bc['id'])
    return errors


def business_hours_text(hours, lang):
    label = {'TW':'官網營業時間', 'JA':'公式営業時間', 'EN':'Official shop hours'}[lang]
    return f"{label} {hours['open']}–{hours['close']}"
