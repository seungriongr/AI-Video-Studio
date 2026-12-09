#!/usr/bin/env python3
"""Portable tests: no CapCut, no original footage, no writes outside temp dirs."""
import copy, json, pathlib, runpy, subprocess, sys, tempfile, unittest
REPO=pathlib.Path(__file__).resolve().parents[1]; ROOT=REPO/'skills'/'video-director'; S=ROOT/'scripts'; FIX=REPO/'tests'/'fixtures'/'specs'
validate=runpy.run_path(str(S/'validate_spec.py'))['validate']
voice=runpy.run_path(str(S/'voice_script.py'))
SAMPLE=json.loads((FIX/'en_clean.json').read_text())
class Specs(unittest.TestCase):
    def test_all_fixture_specs(self):
        paths=list(FIX.glob('*.json')); self.assertGreaterEqual(len(paths),9)
        for p in paths:
            with self.subTest(p=p.name): self.assertEqual(validate(json.loads(p.read_text())),[])
    def test_cap_override(self):
        s=copy.deepcopy(SAMPLE); s['max_sec']=60; self.assertEqual(validate(s),[])     # 3.7: longer formats may set their cap
        s['max_sec']=200; self.assertTrue(validate(s))                                   # but never past 180 s
    def test_invalid_ranges(self):
        for k,v in [('dur',-1),('src',-1),('speed',0),('file',-1),('dur',float('nan')),('src',99999)]:
            with self.subTest(k=k,v=v):
                s=copy.deepcopy(SAMPLE); s['shots'][0][k]=v; self.assertTrue(validate(s))
    def test_overlay_bounds(self):
        for obj in [{'shot':-1,'text':'x'},{'shots':[2,1],'text':'x'},{'at':34,'dur':3,'text':'x'},{'at':0,'dur':0,'text':'x'}]:
            with self.subTest(obj=obj):
                s=copy.deepcopy(SAMPLE); s['texts']=[obj]; self.assertTrue(validate(s))
    def test_music_bounds(self):
        s=copy.deepcopy(SAMPLE); s['music']={'path':'/dummy','durationUs':1000000,'start':2}; self.assertTrue(validate(s))
    def test_no_media_required_for_portable(self):
        # files=True must report missing media; on the production Mac the footage exists -> use a fake path instead
        s=copy.deepcopy(SAMPLE); s['sources']=[dict(x, path='/nonexistent/avs_test.mov') for x in s['sources']]
        self.assertTrue(validate(s,files=True)); self.assertEqual(validate(s),[])
class VoiceFit(unittest.TestCase):
    """V3.0.1: real-voice fitting (pure functions; no media)"""
    vf=runpy.run_path(str(S/'voice_fit.py'))
    def test_group_by_pauses_and_length(self):
        # 3 lines; line 2 spoken with a comma pause -> 4 phrases; long pauses between lines
        segs=[[0.0,1.0],[1.6,2.2],[2.35,3.0],[3.6,4.8]]
        b=self.vf['group'](segs,['只要轉三次彎','第一彎，左轉','到了到了到了'],'zh-TW')
        self.assertEqual(b,[(0.0,1.0),(1.6,3.0),(3.6,4.8)])
    def test_parse_srt(self):
        with tempfile.TemporaryDirectory() as td:
            p=pathlib.Path(td)/'v.srt'; p.write_text('1\n00:00:00,100 --> 00:00:01,500\n先直走\n\n2\n00:00:02,000 --> 00:01:03,250\nTurn left\n',encoding='utf-8')
            c=self.vf['parse_srt'](str(p)); self.assertEqual(len(c),2); self.assertAlmostEqual(c[1][1],63.25); self.assertEqual(c[0][2],'先直走')
    def test_norm_matches_split_rows(self):
        n=self.vf['norm']; self.assertEqual(n('SAMPLE SHOP就在左手邊，')+n('到了！'),n('SAMPLE SHOP就在左手邊，到了！'))
    def test_spec_voice_rules(self):
        s=copy.deepcopy(SAMPLE); s['voice']={'path':'/x/v.m4a','durationUs':5000000,'segments':[{'at':0,'src':0,'dur':1},{'at':0.5,'src':1,'dur':1}]}
        self.assertTrue(any('overlaps' in e for e in validate(s)))
        s['voice']['segments'][1]['at']=1.2; self.assertEqual(validate(s),[])
        s['voice']['segments'][1]['src']=4.5; self.assertTrue(any('outside the voice file' in e for e in validate(s)))
        s['voice']['segments'][1]['src']=1; s['music']={'path':'/x/m.wav','durationUs':9000000,'volume':0.6}
        self.assertTrue(any('ducking' in e for e in validate(s)))
class Voice(unittest.TestCase):
    def test_long_window_uneven_clauses(self):
        # V3-on-Mac regression: 'SAMPLE SHOP就在左手邊，到了！' over a ~3.8s window used to fail
        rows=voice['split_rows']('SAMPLE SHOP就在左手邊，到了！',29.6,33.4,'zh-TW',5.5)
        self.assertEqual(len(rows),2)
        for a,b,_ in rows: self.assertTrue(0.5-1e-9<=b-a<=3.0+1e-9)
        self.assertLessEqual(rows[-1][1],33.4+1e-9)
    def test_split_english(self):
        total,rows=voice['make_rows']({'shots':[{'dur':5}]},{'lang':'en','lines':[{'shots':[0,0],'text':'Turn left. Walk straight.'}]}); self.assertEqual(len(rows),2); self.assertAlmostEqual(rows[-1][1],4.9); self.assertTrue(all(b-a<=3 for a,b,_ in rows))
    def test_split_cjk(self):
        _,rows=voice['make_rows']({'shots':[{'dur':5}]},{'lang':'zh-TW','lines':[{'shots':[0,0],'text':'從九號出口出發。沿著街道直走。'}]}); self.assertEqual(len(rows),2)
    def test_split_ja(self):
        _,rows=voice['make_rows']({'shots':[{'dur':5}]},{'lang':'ja','lines':[{'shots':[0,0],'text':'出口を出ます。まっすぐ進みます。'}]}); self.assertEqual(len(rows),2)
    def test_no_unsafe_split(self):
        with self.assertRaises(ValueError): voice['make_rows']({'shots':[{'dur':5}]},{'lang':'en','lines':[{'shots':[0,0],'text':'Walk straight'}]})
    def test_invalid_and_overrun(self):
        for line in [{'shots':[-1,0],'text':'x'},{'shots':[0,0],'lead':9,'text':'x'},{'shots':[0,0],'text':'This line is too long to speak in the available time window.'}]:
            with self.subTest(line=line),self.assertRaises(ValueError): voice['make_rows']({'shots':[{'dur':1}]},{'lang':'en','lines':[line]})
    def test_srt_rollover(self): self.assertEqual(voice['srt_time'](1000),'00:00:01,000')
    def test_outputs_and_vrew_sheet(self):
        with tempfile.TemporaryDirectory() as td:
            p=pathlib.Path(td); (p/'s.json').write_text(json.dumps({'shots':[{'dur':5}]})); (p/'n.json').write_text(json.dumps({'lang':'en','lines':[{'shots':[0,0],'text':'Turn left. Walk straight.'}]})); pre=str(p/'out')
            subprocess.run([sys.executable,'-I',str(S/'voice_script.py'),str(p/'s.json'),str(p/'n.json'),pre],check=True,capture_output=True)
            subprocess.run([sys.executable,'-I',str(REPO/'skills'/'video-voiceover'/'scripts'/'vrew_sheet.py'),pre,'애덤'],check=True,capture_output=True)
            self.assertEqual((p/'out.txt').read_text().splitlines(),[r['text'] for r in json.loads((p/'out.json').read_text())]); self.assertIn('Walk straight',(p/'out.vrew_sheet.md').read_text()); self.assertIn('00:00:04,900',(p/'out.srt').read_text())
class SrtSplit(unittest.TestCase):
    """3.3.0: TTS tool SRT (one cue per tool clip) -> one cue per script row"""
    ss=runpy.run_path(str(S/'srt_split.py'))
    def test_merged_and_split_cues(self):
        # tool joined rows 1+2 into one cue and split row 3 into two cues; pause at 2.05 s inside cue 1
        cues=[(0.0,4.0,'Exit 9, three turns! Go straight'),(4.2,5.0,'Turn three:'),(5.1,6.5,'right at the sign.')]
        rows=['Exit 9, three turns!','Go straight.','Turn three: right at the sign.']
        segs=[[0.0,2.0],[2.1,4.0],[4.2,5.0],[5.1,6.5]]
        cut,log=self.ss['split'](cues,rows,segs)
        self.assertEqual([r for _,_,r in cut],rows)
        self.assertAlmostEqual(cut[0][1],2.05); self.assertAlmostEqual(cut[1][0],2.05)
        self.assertEqual((cut[1][1],cut[2][0]),(4.0,4.2)); self.assertEqual((cut[2][0],cut[2][1]),(4.2,6.5))
        self.assertIn('pause',log[0])
    def test_no_pause_falls_back_to_characters(self):
        cut,log=self.ss['split']([(0.0,2.0,'左轉直走')],['左轉','直走'],[[0.0,2.0]])
        self.assertAlmostEqual(cut[0][1],1.0); self.assertIn('character estimate',log[0])
    def test_reworded_text_is_refused(self):
        with self.assertRaises(ValueError): self.ss['split']([(0.0,1.0,'Turn right')],['Turn left'],[[0.0,1.0]])
    def test_parse_bom_crlf_and_time_format(self):
        c=self.ss['parse_srt']('\ufeff1\r\n00:00:01,500 --> 00:00:02,250\r\nHi\r\n'); self.assertEqual(c,[(1.5,2.25,'Hi')])
        self.assertEqual(self.ss['ts'](3725.0049),'01:02:05,005')
    def test_pause_never_used_twice_and_rows_keep_order(self):
        # one cue, three rows, one pause (1.5 s) near both boundaries: only row 1 may take it
        cut,_=self.ss['split']([(0.0,3.0,'aa bb cc')],['aa','bb','cc'],[[0.0,1.4],[1.6,3.0]])
        self.assertTrue(all(b>a for a,b,_ in cut)); self.assertAlmostEqual(cut[0][1],1.5)
        # a pause beyond the next row's position is not taken (a row would get zero or negative length)
        cut,_=self.ss['split']([(0.0,4.0,'aa bb cc dd')],['aa','bb','cc','dd'],[[0.0,0.9],[1.1,2.6],[2.8,4.0]])
        self.assertTrue(all(b>a for a,b,_ in cut))
class VoiceFitMatch(unittest.TestCase):
    """3.3.1: a label with the same words as a voice row must not become a subtitle"""
    def test_subtitle_wins_over_label(self):
        m=runpy.run_path(str(S/'voice_fit.py'))['match_texts']
        texts=[{'text':'Exit 3','layer':3},{'text':'Hongik Station, Exit 3.','layer':0}]
        self.assertEqual(m(texts,['Hongik Station,','Exit 3.']),{1:(0,1)})
class DesignKit(unittest.TestCase):
    """3.3.0: Latin capitals are wider than lowercase (all-caps labels used to overlap)"""
    tw=staticmethod(runpy.run_path(str(S/'design_kit.py'))['text_w'])
    def test_caps_wider_than_lowercase(self):
        self.assertGreater(self.tw('GOAL',34),self.tw('goal',34)); self.assertAlmostEqual(self.tw('GOAL',100),264)
    def test_cjk_and_space(self):
        self.assertAlmostEqual(self.tw('左轉',50),100); self.assertAlmostEqual(self.tw('a b',100),130)
class Check(unittest.TestCase):
    def test_target_outside_timeline(self):
        with tempfile.TemporaryDirectory() as td:
            p=pathlib.Path(td); draft={'id':'test','duration':1000000,'canvas_config':{'width':1080,'height':1920},'materials':{'stickers':[{'id':'m'}]},'tracks':[{'type':'sticker','segments':[{'material_id':'m','target_timerange':{'start':900000,'duration':200000}}]}]}; (p/'draft_info.json').write_text(json.dumps(draft)); (p/'draft_meta_info.json').write_text(json.dumps({'draft_fold_path':td})); r=subprocess.run([sys.executable,'-I',str(S/'check.py'),td],capture_output=True,text=True); self.assertNotEqual(r.returncode,0); self.assertIn('invalid target range',r.stdout)
class Studio(unittest.TestCase):
    """3.4.0: project state derived from files, latest versions, cleanup plan safety, cost totals"""
    @classmethod
    def setUpClass(cls):
        import os
        cls.td=tempfile.TemporaryDirectory(); r=pathlib.Path(cls.td.name); cls.r=r
        cfg={'workspace':str(r/'ws'),'scratch':str(r/'scr'),'capcut_projects':str(r/'capcut'),'media_dir':str(r/'m'),
             'draft_prefix':'AVS_','base_draft':'AVS_BASE','profile':str(REPO/'profiles'/'default')}
        (r/'studio.json').write_text(json.dumps(cfg)); cls.old=os.environ.get('AVS_CONFIG'); os.environ['AVS_CONFIG']=str(r/'studio.json')
        cls.m=runpy.run_path(str(S/'studio.py'))
    @classmethod
    def tearDownClass(cls):
        import os
        if cls.old is None: os.environ.pop('AVS_CONFIG',None)
        else: os.environ['AVS_CONFIG']=cls.old
        cls.td.cleanup()
    def test_stems_and_latest(self):
        st=self.m['stems_of'](['TW_map_v7_voice.json','TW_map_v7.json','TW_map_v6.json','JA_quiz_v1.json','TW_map_v7_final.json'])
        self.assertEqual(st,['JA_quiz_v1','TW_map_v6','TW_map_v7','TW_map_v7_final'])
        self.assertEqual(self.m['latest_only'](st),['JA_quiz_v1','TW_map_v7','TW_map_v7_final'])
    def test_drafts_for(self):
        names=['AVS_Hanok_TW_map_v2_20260101','AVS_Hanok_TW_map_v2_final_20260102','AVS_Hanok_TW_map_v20_20260101','OTHER_TW_map_v2_20260101']
        self.assertEqual(self.m['drafts_for']('TW_map_v2',names,'AVS_'),names[:2])
        self.assertEqual(self.m['drafts_for']('DEMO_v1',['AVS_Demo_EN_demo_v1_20260101'],'AVS_'),['AVS_Demo_EN_demo_v1_20260101'])
    def test_stages_from_files_and_next(self):
        P=self.r/'proj'; (P/'specs').mkdir(parents=True); (P/'voice').mkdir()
        (P/'footage.sha1').write_text('x'); (P/'specs'/'TW_a_v1.json').write_text('{}')
        st=self.m['stages'](str(P),'TW_a_v1',[],[],str(self.r/'qa'))
        self.assertEqual(st['spec'],'specs/TW_a_v1.json'); self.assertIsNone(st['voice'])
        self.assertEqual(self.m['next_step'](st),'analysis')
        (P/'voice'/'TW_a_v1.vrew.wav').write_bytes(b''); (P/'voice'/'TW_a_v1_testvoice.aiff').write_bytes(b'')
        self.assertEqual(self.m['stages'](str(P),'TW_a_v1',[],[],str(self.r/'qa'))['voice'],'voice/TW_a_v1.vrew.wav')
    def test_qa_counts_only_for_newest_draft(self):
        import os, time
        P=self.r/'proj2'; P.mkdir(); D=self.r/'scr'/'drafts'; Q=self.r/'qa2'
        for i,n in enumerate(['AVS_X_TW_a_v1_20260101','AVS_X_TW_a_v1_final_20260101']):
            (D/n).mkdir(parents=True,exist_ok=True); os.utime(D/n,(1000+i,1000+i))
        (Q/'AVS_X_TW_a_v1_20260101').mkdir(parents=True); (Q/'AVS_X_TW_a_v1_20260101'/'report.json').write_text(json.dumps({'counts':{'FAIL':0,'WARN':1}}))
        st=self.m['stages'](str(P),'TW_a_v1',os.listdir(D),[],str(Q))
        self.assertEqual(st['draft'],'AVS_X_TW_a_v1_final_20260101'); self.assertIsNone(st['qa']); self.assertIn('not QA',st['_notes']['qa'])
    def test_cleanup_plan_refuses_base_and_foreign(self):
        ch,ref=self.m['plan_cleanup'](['*'],['AVS_BASE','AVS_X_TW_a_v1_20260101','TEST_copy','_regress'],'AVS_BASE',{'AVS_X_TW_a_v1_20260101'})
        self.assertEqual([c['name'] for c in ch],['AVS_X_TW_a_v1_20260101','_regress']); self.assertTrue(ch[0]['installed_copy_in_capcut'])
        self.assertEqual(sorted(n for n,_ in ref),['AVS_BASE','TEST_copy'])
    def test_cost_summary(self):
        t=self.m['cost_summary']([{'kind':'rebuild','n':1},{'kind':'rebuild','n':2},{'kind':'tts_credits','n':4}])
        self.assertEqual((t['rebuild'],t['tts_credits'],t['minutes']),(3,4,0))
class ShotLayer(unittest.TestCase):
    """3.6: shot-level diff (local redo guard), time-coded notes, real walking clock"""
    def setUp(self):
        self.m=runpy.run_path(str(S/'shots.py')); self.k=runpy.run_path(str(S/'design_kit.py'))
    def test_local_redo_changes_only_that_shot(self):
        a=copy.deepcopy(SAMPLE); b=copy.deepcopy(SAMPLE)
        b['texts'].append({'text':'new','shot':2,'x':0,'y':0,'scale':0.5})
        ch,rm,_,_=self.m['diff'](a,b); self.assertEqual(ch,['#2']); self.assertEqual(rm,[])
    def test_timing_shift_is_not_a_change(self):
        a=copy.deepcopy(SAMPLE); b=copy.deepcopy(SAMPLE); b['shots'][0]['dur']+=0.5
        ch,_,_,_=self.m['diff'](a,b); self.assertIn('#0',ch)
        self.assertTrue(all(c=='#0' or any(o.get('at') is not None for o in b['texts']) for c in ch))
    def test_intent_fields_are_not_a_change(self):
        a=copy.deepcopy(SAMPLE); b=copy.deepcopy(SAMPLE); b['shots'][1].update(intent='x',design='y',beat='route')
        self.assertEqual(self.m['diff'](a,b)[0],[])
    def test_note_maps_time_to_shot_and_source(self):
        x=self.m['shot_at'](SAMPLE,SAMPLE['shots'][0]['dur']+0.1); self.assertEqual(x['i'],1)
    def test_walk_clock_is_real_time_and_never_runs_back(self):
        sh=[{'src':30,'dur':2,'speed':2},{'src':40,'dur':1,'speed':1},{'src':38,'dur':1,'speed':0.5},{'src':45,'dur':2,'speed':3}]
        r=self.k['walk_clock'](sh,32,48); vals=[v for _,_,v in r]
        self.assertEqual(r[0][2],0); self.assertAlmostEqual(r[0][0],1.0,2)          # hidden until the walk starts
        self.assertEqual(vals,sorted(vals)); self.assertEqual(vals[-1],16)          # monotonic, ends at src1-src0
        fwd=[{'src':47,'dur':1,'speed':1}]+sh                                            # a flash-forward opening must not set the clock
        r2=self.k['walk_clock'](fwd,32,48,only={1,2,3,4}); self.assertEqual(r2[0][2],0)
class AreaMaps(unittest.TestCase):
    """3.7: walking routes on a street network, honest walking area, store visuals (rights), ring assembly"""
    def setUp(self):
        sys.path.insert(0,str(S)); import geo, map_scene, store_visuals; self.g,self.m,self.v=geo,map_scene,store_visuals
        # a 3x3 street grid ~100 m apart, plus one footway shortcut
        el=[];nid=1;ids={}
        for r in range(3):
            for c in range(3):
                ids[(r,c)]=nid; el.append({'type':'node','id':nid,'lat':37.55+r*0.0009,'lon':126.92+c*0.00113}); nid+=1
        w=100
        for r in range(3):
            el.append({'type':'way','id':w,'nodes':[ids[(r,c)] for c in range(3)],'tags':{'highway':'residential'}}); w+=1
        for c in range(3):
            el.append({'type':'way','id':w,'nodes':[ids[(r,c)] for r in range(3)],'tags':{'highway':'residential'}}); w+=1
        el.append({'type':'way','id':w,'nodes':[ids[(0,0)],ids[(1,1)]],'tags':{'highway':'motorway'}})  # never walked
        self.osm={'elements':el}; self.ids=ids
    def test_route_follows_streets_not_straight_line(self):
        n=self.g.Net(self.osm); a=(37.55,126.92); b=(37.5509,126.92113)
        r=n.route(a,b); straight=self.g.hav(a,b)
        self.assertGreater(r['metres'],straight*1.3)     # the diagonal motorway is not walkable: around the block
        self.assertEqual(self.g.minutes(r['metres']),self.g.minutes(r['metres'],1.2))
    def test_walkshed_grows_with_time(self):
        n=self.g.Net(self.osm); P=self.m.Proj(37.55,126.92)
        near=self.m.walkshed(n,[(37.55,126.92)],P,60); far=self.m.walkshed(n,[(37.55,126.92)],P,400)
        self.assertLess(len(near),len(far)); self.assertTrue(all(s[4]<=400 for s in far))
    def test_rings_join_open_ways(self):
        r=self.m._rings([[(0,0),(1,0)],[(1,1),(1,0)],[(1,1),(0,1),(0,0)]])
        self.assertEqual(len(r),1); self.assertEqual(r[0][0],r[0][-1])
    def test_sign_match_tolerates_ocr_confusions(self):
        self.assertTrue(self.v.match('CAFE L0TUS',['CAFE LOTUS']))
        self.assertTrue(self.v.match('GREEN MARKEI',['GREEN MARKET']))
        self.assertFalse(self.v.match('PHARMACY',['CAFE LOTUS']))
    def test_only_publishable_rights_are_picked(self):
        with tempfile.TemporaryDirectory() as d:
            f=pathlib.Path(d)/'a.jpg'; f.write_bytes(b'x'); idx=pathlib.Path(d)/'i.json'
            idx.write_text(json.dumps({'assets':[{'branch':'b1','file':str(f),'rights':'reference-only','score':9},
                                                 {'branch':'b2','file':str(f),'rights':'brand-site','score':1}]}))
            self.assertIsNone(self.v.pick(str(idx),'b1'))
            self.assertIsNone(self.v.pick(str(idx),'b2'))
            self.assertIsNotNone(self.v.pick(str(idx),'b2',allow_unconfirmed=True))

class ReviewStudio(unittest.TestCase):
    """3.8: review segments never change the cut; notes resolve to shots, texts and map time; candidate rules only"""
    def setUp(self):
        sys.path.insert(0,str(S)); import review_studio; self.r=review_studio
    def spec(self, d):
        m=pathlib.Path(d)/'area_map.mp4'; m.write_bytes(b'')
        return {'sources':[{'path':str(m),'durationUs':20000000,'width':1080,'height':1920}],
                'shots':[{'id':'hook','src':0,'dur':2.8,'file':0},{'id':'map','src':2.8,'dur':7.2,'file':0}],
                'texts':[{'text':'Exit 3','x':0,'y':0.7,'scale':0.8,'at':0,'dur':2.6},{'text':'far away','x':0,'y':-0.8,'scale':0.6,'at':0,'dur':2.6}]}
    def test_segments_snap_to_cuts_and_cover_video(self):
        sg=self.r.segments(10.0,[2.8],2.0)
        self.assertEqual(sg[0]['t0'],0.0); self.assertEqual(sg[-1]['t1'],10.0)
        self.assertIn(2.8,[x['t1'] for x in sg])                       # the boundary moved onto the real cut
        self.assertTrue(all(0.8<=x['t1']-x['t0']<=2.9 for x in sg))
    def test_resolve_hits_shot_text_and_map_time(self):
        with tempfile.TemporaryDirectory() as d:
            sp=pathlib.Path(d)/'s.json'; sp.write_text(json.dumps(self.spec(d)))
            n=pathlib.Path(d)/'notes.json'
            n.write_text(json.dumps({'version':'v1','notes':[
                {'id':'a','t0':0.5,'t1':1.5,'text':'title bigger','scope':'local','boxes':[{'x':0.3,'y':0.1,'w':0.4,'h':0.1,'tag':'title'}]},
                {'id':'b','t0':4.0,'t1':5.0,'text':'route slower','scope':'local','boxes':[]}]}))
            out,md=self.r.resolve(str(n),str(sp))
            self.assertEqual([s['id'] for s in out[0]['shots']],['hook'])
            self.assertEqual([t['text'] for t in out[0]['texts']],['Exit 3'])   # the box hits the top text only
            self.assertEqual(out[1]['map'][0]['map_t'],[4.0,5.0])
            self.assertEqual(out[1]['only'],['map']); self.assertIn('--only map',md)
    def test_promote_writes_candidate_not_rule(self):
        with tempfile.TemporaryDirectory() as d:
            n=pathlib.Path(d)/'n.json'; n.write_text(json.dumps({'notes':[{'id':'a','text':'logo smaller'}]}))
            fb=pathlib.Path(d)/'feedback.md'; fb.write_text('# feedback\n')
            self.r.promote(str(n),'a',str(fb)); self.assertIn('CANDIDATE',fb.read_text()); self.assertIn('NOT a rule',fb.read_text())

class VoiceTiming(unittest.TestCase):
    """3.9: free-length formats take their section lengths from the real voice (never a sped-up voice)"""
    def setUp(self):
        sys.path.insert(0,str(S)); import voice_timing; self.v=voice_timing
        self.lines=[{'shots':[0,0],'text':'Where to go?'},{'shots':[1,1],'text':'Three spots, all near.'},{'shots':[2,2],'text':'A, Yeonnam: Exit 3.'}]
        self.cues=[(0.0,1.6,'Where to go?'),(1.8,3.9,'Three spots, all near.'),(4.2,4.5,'A,'),(4.6,6.0,'Yeonnam: Exit 3.')]
    def test_sections_follow_the_voice(self):
        t=self.v.timing(self.lines,self.cues,lead=0.15,first_min=2.4,tail=0.9)
        self.assertEqual(t['starts'],[0.0,2.4,4.05])            # cover held to 2.4 s; section 2 starts 0.15 s before its line
        self.assertEqual(t['dur'],6.9)
    def test_too_long_or_mismatched_fails(self):
        with self.assertRaises(ValueError): self.v.timing(self.lines,self.cues,max_sec=5)
        bad=self.cues[:-1]+[(4.6,6.0,'Yeonnam: Exit 4.')]
        with self.assertRaises(ValueError): self.v.timing(self.lines,bad)
    def test_short_rows_merge_and_plan_to_section_end(self):
        t=self.v.timing(self.lines,self.cues,first_min=2.4)
        rows=self.v.plan_rows(self.lines,self.cues,t)
        self.assertEqual([r[3] for r in rows],['Where to go?','Three spots, all near.','A, Yeonnam: Exit 3.'])  # 'A,' never flashes alone
        self.assertEqual(rows[1][2],4.05); self.assertEqual(rows[2][2],t['dur'])
    def test_hold_adds_a_pause_without_stretching(self):
        t=self.v.timing(self.lines,self.cues,first_min=2.4,hold={2:0.6})
        self.assertEqual(t['starts'],[0.0,2.4,4.65]); self.assertEqual(t['dur'],7.5)
        sp={'shots':[{'dur':t['dur']}],'voice':{'durationUs':6200000,'segments':[]},'texts':[]}
        seg=self.v.place(sp,t)['voice']['segments']
        self.assertEqual([(s['at'],s['src']) for s in seg],[(0.0,0.0),(1.8,1.8),(4.8,4.2)])   # later, same source
        self.assertEqual(round(seg[1]['dur'],3),2.4)                                          # clip length unchanged
    def test_sentence_end_row_joins_the_question(self):
        lines=[{'shots':[0,0],'text':'Early drop-off? Go A. Late pick-up? A or C.'}]
        cues=[(0,1.2,'Early drop-off?'),(1.3,1.8,'Go A.'),(1.9,3.0,'Late pick-up?'),(3.1,3.6,'A or C.')]
        t=self.v.timing(lines,cues,first_min=0,min_section=0)
        self.assertEqual([r[3] for r in self.v.plan_rows(lines,cues,t)],['Early drop-off? Go A.','Late pick-up? A or C.'])
    def test_fixed_title_is_never_the_subtitle(self):
        mt=runpy.run_path(str(S/'voice_fit.py'))['match_texts']
        texts=[{'text':'Where to leave\nyour bags','layout':'fixed','layer':2},{'text':'Where to leave your bags','layer':0}]
        self.assertEqual(mt(texts,['Where to leave your bags?']),{1:(0,0)})
        self.assertEqual(mt(texts[:1],['Where to leave your bags?']),{})
    def test_place_is_continuous_and_styles_subtitles(self):
        t=self.v.timing(self.lines,self.cues,first_min=2.4); t['rows']=[{'text':r[3]} for r in self.v.plan_rows(self.lines,self.cues,t)]
        sp={'shots':[{'dur':t['dur']}],'voice':{'durationUs':6200000,'segments':[]},
            'subtitle_style':{'y':-0.5,'color':'#141414','by_time':[{'from':0,'to':2.4,'set':{'color':'#FFFFFF'}}]},
            'texts':[{'text':'Where to go?','at':0,'dur':3,'layout':'fixed','y':0.2},
                     {'text':'Where to go?','at':0.0,'dur':1.6,'y':0.5},
                     {'text':'Three spots, all near.','at':1.75,'dur':1.9,'y':0.5},
                     {'text':'A, Yeonnam: Exit 3.','at':4.15,'dur':1.0,'y':0.5}]}
        out=self.v.place(sp,t); seg=out['voice']['segments']
        self.assertEqual([(s['at'],s['src']) for s in seg],[(0.0,0.0),(1.8,1.8),(4.2,4.2)])       # true time, contiguous
        self.assertTrue(all(abs(a['at']+a['dur']-b['at'])<1e-6 for a,b in zip(seg,seg[1:])))
        subs=[x for x in out['texts'] if x.get('layout')!='fixed']
        self.assertEqual([x['text'] for x in subs],['Three spots, all near.','A, Yeonnam: Exit 3.'])   # title repeat dropped
        self.assertEqual(subs[0]['color'],'#FFFFFF'); self.assertEqual(subs[1]['color'],'#141414'); self.assertEqual(subs[1]['y'],-0.5)
        self.assertGreaterEqual(subs[0]['at']+subs[0]['dur'],4.1)                                    # pause bridged, no blink
        self.assertEqual(out['texts'][0]['y'],0.2)                                                   # fixed title untouched

class AssetsAndSound(unittest.TestCase):
    """asset library + store-visual picking + synthesized SFX (no image_scan binary, no audio files needed)"""
    def setUp(self): sys.path.insert(0,str(S))
    def test_pick_skips_faces_dups_and_unlicensed(self):
        import store_visuals as SV
        with tempfile.TemporaryDirectory() as d:
            f=lambda n:((pathlib.Path(d)/n).write_bytes(b'x'),str(pathlib.Path(d)/n))[1]
            A=lambda n,**k:{'branch':'b','file':f(n),'rights':'owned','uses':['photo_card'],'score':0.5,**k}
            idx={'assets':[A('faces.jpg',score=0.9,privacy='faces'),A('dup.jpg',score=0.8,dup_of='x'),
                           A('site.jpg',score=0.95,rights='brand-site'),A('ok.jpg')]}
            ix=pathlib.Path(d)/'i.json'; ix.write_text(json.dumps(idx))
            self.assertTrue(SV.pick(str(ix),'b')['file'].endswith('ok.jpg'))
            self.assertTrue(SV.pick(str(ix),'b',allow_unconfirmed=True)['file'].endswith('site.jpg'))
    def test_library_add_dedupes_by_content(self):
        import asset_library as AL
        with tempfile.TemporaryDirectory() as d:
            a=pathlib.Path(d)/'a.jpg'; a.write_bytes(b'same'); b=pathlib.Path(d)/'b.jpg'; b.write_bytes(b'same')
            lib=pathlib.Path(d)/'lib'
            self.assertEqual(AL.add(str(lib),[str(a),str(b)],'br','test','owned',area='x'),1)
            self.assertEqual(AL.add(str(lib),[str(a)],'br','test','owned',area='x'),0)      # incremental: known file skipped
            with self.assertRaises(SystemExit): AL.add(str(lib),[str(a)],'br','test','whatever')
    def test_sfx_whoosh_ends_on_cut(self):
        import sfx
        man={'file':'s.wav','durationUs':1,'licence':'original','sounds':[{'name':'whoosh','src':1.0,'dur':0.5},{'name':'pop','src':0,'dur':0.1}]}
        h=sfx.hits(man,[('whoosh',3.0),('pop',1.0),('whoosh',0.2),('nope',1)],0.3)['hits']
        self.assertEqual([(x['name'],x['at']) for x in h],[('pop',1.0),('whoosh',2.5)])        # too-early whoosh dropped

class AreaGuide(unittest.TestCase):
    """generic Mode B engine: facts wording, never-guess rules (no map rendering here)"""
    def setUp(self):
        sys.path.insert(0,str(S)); import area_guide; self.a=area_guide
    def test_hours_parse_or_fail(self):
        h=self.a.parse_hours('매일 9:00-18:30'); self.assertEqual((h['open'],h['close'],h['daily']),('09:00','18:30',True))
        self.assertFalse(self.a.parse_hours('10:00~20:00')['daily'])
        with self.assertRaises(SystemExit): self.a.parse_hours('weekdays only')     # unknown wording is never guessed
    def test_exit_ranges(self):
        self.assertEqual(self.a.ranges(['1','2','3','5','7','8']),['1–3','5','7, 8'])
    def test_spoken_times(self):
        st=self.a.say_time
        self.assertEqual(st('zh-TW','09:00','open'),'早上九點'); self.assertEqual(st('zh-TW','18:30','close'),'晚上六點半')
        self.assertEqual(st('ja','20:00','close'),'夜8時'); self.assertEqual(st('en','18:30','close'),'6:30 p.m.'); self.assertEqual(st('en','09:00','open'),'9 a.m.')
    def test_sections_follow_branch_count(self):
        st,dur=self.a.sections({'branches':[{}]*3}); self.assertEqual(len(st),7); self.assertLessEqual(dur,35)
        with self.assertRaises(SystemExit): self.a.sections({'branches':[{}]*2},{'starts':[0,1,2],'dur':9})
    def test_subtitle_rows_are_sentences(self):
        sr=self.a.split_rows
        self.assertEqual(sr('Early drop-off? Go A. Late pick-up? Go B. Screenshot this!','en'),['Early drop-off? Go A. Late pick-up? Go B.','Screenshot this!'])
        self.assertEqual(sr('A, Anguk Station: right by Exit 3, open nine to six thirty.','en'),['A, Anguk Station: right by Exit 3,','open nine to six thirty.'])
        self.assertTrue(all(len(r)<=26 for r in sr('想來安國和仁寺洞寄行李嗎？BeeLiber在這裡有兩家分店，離地鐵出口都只要七分鐘以內，非常方便。','zh-TW')))

    def test_long_subtitle_breaks_once_and_fits(self):
        a=self.a
        for L,t in [('ja','A、安国駅店。3番出口のすぐそば、朝9時から夜6時半まで。'),('zh-TW','早上寄選A，晚上取選B。截圖存起來吧！'),
                    ('en','B, Insadong: six to seven minutes from Exit 4, open ten.')]:
            r=a.wrap_balanced(t,L); ls=r.split('\n')
            self.assertEqual(len(ls),2); self.assertTrue(all(a.K.text_w(x,a.SUB_PX)<=800 for x in ls)); self.assertGreater(min(len(x) for x in ls),3)
        self.assertEqual(a.wrap_balanced('Go A.','en'),'Go A.')

    def test_adaptive_iteration_decision(self):
        d=self.a.decide
        self.assertEqual(d([6.5],1,100,1)[0],'continue')
        self.assertEqual(d([6.5,7.0,7.5],3,300,3)[0],'continue')
        self.assertEqual(d([7.5,7.6,7.7],3,300,3)[0],'stop')                       # plateau
        self.assertEqual(d([7.5,7.6,7.7],3,300,3,defect_removed=True)[0],'continue')
        self.assertEqual(d([6,7],8,300,2)[0],'stop')                                # budget
    def test_banned_words_and_copy_hash(self):
        pk={'banned':{'all':['24/7'],'EN':['cheap']}}
        self.assertEqual(self.a.banned_hits(pk,'EN',['Cheap bags','open 24/7']),['24/7','cheap'])
        self.assertEqual(self.a.banned_hits(pk,'JA',['安心']),[])
        self.assertNotEqual(self.a.copy_hash(['a'],['b']),self.a.copy_hash(['a'],['c']))   # any screen edit needs a new review
    def test_voice_auto_gain(self):
        sys.path.insert(0,str(S)); import voice_fit
        v,pk,r=voice_fit.auto_gain(1.6,-14.4); self.assertLessEqual(pk,-1.5); self.assertLess(v,0.8)       # hot TTS: turned down
        v,pk,r=voice_fit.auto_gain(-8,-22); self.assertEqual(v,1.0); self.assertEqual(r,-22)               # never boosted above 1.0
        v,pk,r=voice_fit.auto_gain(-3,-12); self.assertAlmostEqual(r,-16,1)                                 # loud but clean: to -16

    def test_narration_ranges_and_single_choice(self):
        hrs=lambda o,c:{'open':o,'close':c,'daily':True}
        f={'date':'2026-01-01','max_min':7,'early':['A'],'late':['A'],'best':{'3':['A'],'4':['A']},
           'branches':[{'g':'A','near_exit':'3','hours':hrs('09:00','20:00'),'walk':{'min':1,'min_hi':1,'metres':40,'max_m':40}},
                       {'g':'B','near_exit':'4','hours':hrs('10:00','18:00'),'walk':{'min':6,'min_hi':7,'metres':450,'max_m':530}}]}
        cfg={'area':{'EN':'Old Town'},'station':{'name':{'EN':'Old Town Stn'}},'branches':[{'name':{'EN':'Station'}},{'name':{'EN':'Market'}}]}
        v=dict(hook='Bags in {area}?',area='{n} spots.',branch_near='{g}, {name}: by Exit {exit_say}.',branch='{g}: {min_phrase} from Exit {exit_say}.',
               branch_range='{g}, {name}: {min_lo_say} to {min_hi_say} minutes from Exit {exit_say}.',chooser='Early {early}, late {late}.',chooser_one='Go {early}.',end='Book now.')
        lines=self.a.narration(f,cfg,{'EN':{'voice':v,'exit_row':'{exits} → {to}'}},'EN')
        self.assertEqual(lines,['Bags in Old Town?','two spots.','A, Station: by Exit 3.','B, Market: six to seven minutes from Exit 4.','Go A.','Book now.'])
        self.assertEqual(self.a.words(f,cfg,{'EN':{'exit_row':'{exits} → {to}'}},'EN')['exit_rows'],[])   # one exit group: no table

if __name__=='__main__': unittest.main(verbosity=2)
