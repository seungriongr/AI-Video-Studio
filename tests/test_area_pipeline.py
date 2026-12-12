"""Portable synthetic regressions; no accounts, public downloads, private projects or native apps."""
import copy
import datetime as dt
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]
S = REPO / 'skills/video-director/scripts'
sys.path.insert(0, str(S))
import area_pipeline as P
import area_context as C
import area_guide as A
import link_skills


class AreaFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.now = dt.datetime.now(dt.timezone.utc)
        def save(name, data):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data))
            return str(path)
        self.save = save
        sources = []
        for name, kind, url in [('official', 'official_live', 'https://example.test/branches'),
                                ('naver', 'naver_live', 'https://map.naver.com/p/synthetic-test')]:
            artifact = self.root / (name + '.txt'); artifact.write_text('synthetic observation only')
            sources.append(dict(id=name, kind=kind, artifact=str(artifact), sha256=P.sha(artifact), url=url,
                                checked_at=self.now.isoformat(), acquired_at=self.now.isoformat(), method='synthetic fixture'))
        branches = []
        records = []
        for name, lat in [('north', 37.5002), ('south', 37.5202)]:
            row = dict(id=name, addr=name+' test road', addr_ko=name+' synthetic address', hours='10:00-20:00', status='open',
                       supports_storage=False, supports_delivery=True, lat=lat, lon=127.0001, coord_evidence='CONFIRMED synthetic fixture')
            branches.append(row)
            fields = {k: row[k] for k in ('addr','hours','status','supports_storage','supports_delivery')}
            fields.update(hours_scope='shop_business_hours', hours_source='official')
            records.append(dict(id=name, identity='matched_name_and_address', official_source='official', naver_source='naver',
                                official_fields=fields, naver_walk=dict(exit='9' if name=='north' else '8',mode='walk',metres=20),
                                footage_verification='none', footage_note='No real footage in a synthetic test.',
                                visual_fallback_reason='Synthetic map-only fixture.'))
        nodes = [dict(type='node',id=i,lat=lat,lon=lon,tags=tags) for i,lat,lon,tags in [
            (1,37.5,127.0,{}),(2,37.5001,127.0,{'railway':'subway_entrance','ref':'9'}),
            (3,37.5002,127.0001,{}),(4,37.50005,127.0004,{'railway':'subway_entrance','ref':'7'}),
            (10,37.52,127.0,{}),(11,37.5201,127.0,{'railway':'subway_entrance','ref':'8'}),(12,37.5202,127.0001,{})]]
        nodes.append(dict(type='way',id=100,nodes=[2,3,4,11,12],tags={'highway':'footway'}))
        names = lambda text: {lang:text for lang in ('TW','JA','EN')}
        self.cfg = dict(service='airport_delivery', date=self.now.date().isoformat(), langs=['TW','JA','EN'],
                        db=save('db.json',{'branches':branches}), visuals=save('visuals.json',{'assets':[]}),
                        osm=save('osm.json',{'elements':nodes}), pack=save('pack.json',{}), brand=save('brand.json',{}),
                        station={'osm_node':1,'name':names('North station')}, draft_prefix='AVS_Test',base='AVS_BASE',
                        drafts=str((self.root/'drafts').resolve()), branches=[{'id':b['id'],'name':names(b['id'])} for b in branches])
        self.cfg['station_contexts'] = [dict(station=self.cfg['station'],branch_ids=['north'],verified_access_exit='9'),
                                       dict(station={'osm_node':10,'name':names('South station')},branch_ids=['south'],verified_access_exit='8')]
        self.evidence = dict(sources=sources,branches=records,scope_note='Two synthetic station contexts.',map_estimate_policy='OSM estimates, never navigation-provider distances.')
        self.cfg['evidence'] = save('evidence.json',self.evidence)

    def authorized_photo(self):
        f=self.root/'photo.bin';f.write_bytes(b'synthetic asset; not a real storefront')
        asset=dict(branch='north',kind='photo',file=str(f),rights='partner-licensed',source_kind='brand-site',
                   source_url='https://example.test/photo',sha256=P.sha(f),authorization={'scope':'test project','basis':'explicit fixture authorization'},
                   width=600,height=338,preserve_full_storefront=True,uses=['photo_card'])
        self.save('visuals.json',{'assets':[asset]})
        return asset

    def voice_inputs(self):
        audio=self.root/'test-audio.bin';audio.write_bytes(b'presence fixture, not decoded by the evidence gate')
        timing=self.save('timing.json',{'starts':[0,2,4,6,8,10],'dur':12})
        plan=self.save('plan.json',[{'start':0,'end':2,'text':'A synthetic line.'}])
        srt=self.root/'test.srt';srt.write_text('1\n00:00:00,000 --> 00:00:01,800\nA synthetic line.\n')
        self.cfg['voice_inputs']={lang:dict(audio=str(audio),timing=timing,plan=plan,srt=str(srt)) for lang in self.cfg['langs']}

    def test_current_synthetic_evidence(self): self.assertEqual(P.gate(self.cfg,self.evidence),[])
    def test_cached_evidence_is_not_live(self):
        self.evidence['sources'][0]['acquired_at']=(self.now-dt.timedelta(days=3)).isoformat()
        self.assertTrue(any('stale' in x for x in P.gate(self.cfg,self.evidence)))
    def test_offset_is_required(self):
        self.evidence['sources'][0]['checked_at']=self.now.replace(tzinfo=None).isoformat()
        self.assertTrue(any('invalid source' in x for x in P.gate(self.cfg,self.evidence)))
    def test_offsets_are_compared_as_instants(self):
        for source in self.evidence['sources']:
            source['checked_at']=self.now.astimezone(dt.timezone(dt.timedelta(hours=9))).isoformat()
            source['acquired_at']=self.now.isoformat()
        self.assertEqual(P.gate(self.cfg,self.evidence),[])
    def test_source_artifact_change_blocks(self):
        Path(self.evidence['sources'][0]['artifact']).write_text('changed')
        self.assertTrue(any('source changed' in x for x in P.gate(self.cfg,self.evidence)))
    def test_name_only_match_blocks(self):
        self.evidence['branches'][0]['identity']='name_only'
        self.assertTrue(any('identity' in x for x in P.gate(self.cfg,self.evidence)))
    def test_place_card_is_not_walk_navigation(self):
        self.evidence['branches'][0]['naver_walk']['mode']='place_card'
        self.assertTrue(any('walking candidate' in x for x in P.gate(self.cfg,self.evidence)))
    def test_delivery_only_branch_cannot_make_storage_guide(self):
        self.cfg['service']='storage'
        self.assertTrue(any('supports_storage' in x for x in P.gate(self.cfg,self.evidence)))
    def test_delivery_support_must_be_explicit(self):
        self.evidence['branches'][0]['official_fields'].pop('supports_delivery')
        self.assertTrue(any('not confirmed' in x for x in P.gate(self.cfg,self.evidence)))
    def test_changed_official_hours_block(self):
        self.evidence['branches'][0]['official_fields']['hours']='10:00-21:00'
        self.assertTrue(any('differs' in x for x in P.gate(self.cfg,self.evidence)))
    def test_shop_hours_require_scope(self):
        self.cfg['show_official_business_hours']=True
        self.evidence['branches'][0]['official_fields'].pop('hours_scope')
        self.assertTrue(any('official scope' in x for x in P.gate(self.cfg,self.evidence)))
    def test_explicit_official_shop_hours_pass(self):
        self.cfg['show_official_business_hours']=True
        self.assertEqual(P.gate(self.cfg,self.evidence),[])
    def test_photo_requires_project_authorization(self):
        asset=self.authorized_photo();asset.pop('authorization');self.save('visuals.json',{'assets':[asset]})
        self.assertTrue(any('authorization' in x for x in P.gate(self.cfg,self.evidence)))
    def test_photo_change_blocks(self):
        asset=self.authorized_photo();Path(asset['file']).write_bytes(b'changed')
        self.assertTrue(any('hash invalid' in x for x in P.gate(self.cfg,self.evidence)))
    def test_missing_photo_is_not_treated_as_a_visual(self):
        asset=self.authorized_photo();Path(asset['file']).unlink()
        self.assertTrue(any('visual file missing' in x for x in P.gate(self.cfg,self.evidence)))
    def test_no_photo_requires_honest_fallback(self):
        self.evidence['branches'][0].pop('visual_fallback_reason')
        self.assertTrue(any('explicit map-only fallback' in x for x in P.gate(self.cfg,self.evidence)))
    def test_voice_inputs_match(self):
        self.voice_inputs();self.assertEqual(P.gate(self.cfg,self.evidence),[])
    def test_missing_voice_language_blocks(self):
        self.voice_inputs();self.cfg['voice_inputs'].pop('EN')
        self.assertTrue(any('every language' in x for x in P.gate(self.cfg,self.evidence)))
    def test_voice_srt_cannot_reword_plan(self):
        self.voice_inputs();Path(self.cfg['voice_inputs']['EN']['srt']).write_text('1\n00:00:00,000 --> 00:00:01,800\nA different shop.\n')
        self.assertTrue(any('text differs' in x for x in P.gate(self.cfg,self.evidence)))
    def test_voice_overrun_blocks(self):
        self.voice_inputs();t=P.load(self.cfg['voice_inputs']['EN']['timing']);t['dur']=36;self.save('timing.json',t)
        self.assertTrue(any('invalid measured voice section timing' in x for x in P.gate(self.cfg,self.evidence)))
    def test_invalid_voice_timing_does_not_use_another_languages_timing(self):
        self.voice_inputs();self.cfg['voice_inputs']['EN']['timing']=str(self.root/'missing.json')
        self.assertTrue(any('missing/invalid measured voice timing: EN' in x for x in P.gate(self.cfg,self.evidence)))
    def test_nonfinite_negative_or_shifted_section_start_blocks(self):
        self.voice_inputs()
        original=P.load(self.cfg['voice_inputs']['EN']['timing'])
        for first in [float('nan'), -1, 0.5]:
            t=copy.deepcopy(original);t['starts'][0]=first;self.save('timing.json',t)
            self.assertTrue(any('invalid measured voice section timing' in x for x in P.gate(self.cfg,self.evidence)))
    def test_subprocess_paths_expand_tilde_and_relative_inputs(self):
        self.voice_inputs();before=copy.deepcopy(self.cfg)
        self.cfg['voice_inputs']['EN']['audio']='~/voice.wav'
        self.cfg['voice_inputs']['EN']['plan']='voice/plan.json'
        resolved=P.resolve_config_paths(self.cfg,self.root)
        self.assertEqual(resolved['voice_inputs']['EN']['audio'],str((Path.home()/'voice.wav').resolve()))
        self.assertEqual(resolved['voice_inputs']['EN']['plan'],str((self.root/'voice/plan.json').resolve()))
        self.assertEqual(self.cfg['voice_inputs']['EN']['audio'],'~/voice.wav')
    def test_relative_photo_paths_are_materialized_without_modifying_source(self):
        asset=self.authorized_photo();asset['file']='photo.bin';self.save('visuals.json',{'assets':[asset]})
        before=Path(self.cfg['visuals']).read_bytes();project=self.root/'project';(project/'area').mkdir(parents=True)
        cfg=copy.deepcopy(self.cfg);P.materialize_visual_paths(cfg,project,'probe',self.root)
        self.assertEqual(P.load(cfg['visuals'])['assets'][0]['file'],str((self.root/'photo.bin').resolve()))
        self.assertEqual(Path(self.cfg['visuals']).read_bytes(),before)
        with self.assertRaises(ValueError):P.materialize_visual_paths(copy.deepcopy(self.cfg),project,'probe',self.root)
    def test_unsafe_draft_names_cannot_escape_scratch(self):
        self.cfg['draft_prefix']='../outside'
        with self.assertRaises(ValueError):P.draft_names(self.cfg,'test')
    def test_drafts_resolve_from_config_not_a_personal_test_folder(self):
        self.assertEqual(P.draft_root(self.cfg,S.parent),(self.root/'drafts').resolve())
    def test_existing_tag_refuses_before_rewriting(self):
        project=self.root/'project';(project/'area').mkdir(parents=True)
        protected=project/'area/facts_old.json';protected.write_text('do not rewrite')
        config=self.save('area.json',self.cfg)
        result=subprocess.run([sys.executable,'-I',str(S/'area_pipeline.py'),'stills',config,str(project),'--tag','old'],capture_output=True,text=True)
        self.assertNotEqual(result.returncode,0);self.assertIn('before writing',result.stderr);self.assertEqual(protected.read_text(),'do not rewrite')
    def test_each_branch_keeps_own_station(self):
        facts=C.contextual_facts(A,self.cfg)
        self.assertEqual([b['station_context']['osm_node'] for b in facts['branches']],[1,10])
        self.assertEqual([b['near_exit'] for b in facts['branches']],['9','8'])
    def test_verified_access_exit_is_used_without_shortest_claim(self):
        self.cfg['station_contexts'][0]['verified_access_exit']='7'
        facts=C.contextual_facts(A,self.cfg)
        self.assertEqual(facts['branches'][0]['near_exit'],'7')
        self.assertIn('not a global shortest',facts['branches'][0]['access_selection'])
    def test_same_number_at_different_stations_has_distinct_map_identity(self):
        d=P.load(self.cfg['osm']);next(n for n in d['elements'] if n['id']==11)['tags']['ref']='9';self.save('osm.json',d)
        self.cfg['station_contexts'][1]['verified_access_exit']='9'
        facts=C.contextual_facts(A,self.cfg)
        self.assertEqual([b['near_exit'] for b in facts['branches']],['9','9'])
        self.assertEqual(len(facts['exits']),2)
        self.assertNotEqual(facts['branches'][0]['exit_key'],facts['branches'][1]['exit_key'])
        self.assertEqual(list(facts['best'].values()),[['A'],['B']])
        self.assertEqual({e['display_number'] for e in facts['exits'].values()},{'9'})
        self.assertNotEqual(*[e['lat'] for e in facts['exits'].values()])
    def test_duplicate_branch_station_membership_stops(self):
        self.cfg['station_contexts'].append(copy.deepcopy(self.cfg['station_contexts'][0]))
        with self.assertRaisesRegex(ValueError,'multiple station'):C.contextual_facts(A,self.cfg)
    def test_facts_report_names_both_stations(self):
        text=C.facts_report(A,C.contextual_facts(A,self.cfg),self.cfg)
        self.assertIn('North station',text);self.assertIn('South station',text);self.assertNotIn('from station',text)
    def test_photo_placeholder_does_not_hide_service_row(self):
        asset=self.authorized_photo();facts=C.contextual_facts(A,self.cfg)
        self.cfg['show_official_business_hours']=True
        for lang in self.cfg['langs']:
            pack={lang:dict(pick_t='Choose a station',handover_note='Check the booking cutoff',service_note='Delivery, not storage')}
            scene={'camera':[],'layers':[]}
            for b in facts['branches']:
                rows=[dict(text='',size=420,gap=.02),dict(text=b['g']+'   Branch',size=64),dict(text='Partner',size=30),dict(text='Exit',size=40),dict(text='Storage 10:00–20:00',size=36)]
                scene['layers'].append(dict(type='card',rows=rows,sy=610,pad=44,h=790))
            scene['layers'].append(dict(type='image',path=asset['file'],sx=84,sy=634,w=912,h=400,zoom=.08))
            C.apply_context(A,scene,{},facts,self.cfg,pack,lang,[0,2,4,10,16,22])
            image=scene['layers'][-1] if scene['layers'][-1].get('type')=='image' else next(x for x in scene['layers'] if x.get('type')=='image')
            self.assertAlmostEqual(image['w']/image['h'],600/338);self.assertEqual(image['zoom'],0)
            for card in (x for x in scene['layers'] if x.get('type')=='card'):
                text=[r['text'] for r in card['rows']]
                self.assertIn('Check the booking cutoff',text);self.assertFalse(any(t.startswith('Storage ') for t in text))
                self.assertTrue(any('10:00–20:00' in t for t in text));self.assertLessEqual(card['sy']+card['h'],1495)
    def test_missing_branch_card_is_not_silently_accepted(self):
        with self.assertRaisesRegex(ValueError,'not all branch'):
            C.apply_context(A,{'layers':[]},{},C.contextual_facts(A,self.cfg),self.cfg,{'EN':{'pick_t':'Choose'}},'EN',[0,2,4,10,16,22])
    def test_only_exact_approved_business_hours_are_allowed(self):
        text=C.business_hours_text({'open':'10:00','close':'20:00'},'EN')
        self.assertEqual(P.service_copy_errors([text],[text]),[])
        self.assertTrue(P.service_copy_errors(['Official shop hours 10:00–21:00'],[text]))
        self.assertTrue(P.service_copy_errors(['Early drop-off: opens 10:00']))


class SkillLinks(unittest.TestCase):
    def test_link_idempotency_and_preserved_collisions(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);repo=root/'repo';target=root/'project/.agents/skills'
            for name in ['video-director','video-voiceover']:
                p=repo/'skills'/name;p.mkdir(parents=True);(p/'SKILL.md').write_text('synthetic skill')
            first=link_skills.link_skills(repo,target);self.assertTrue(all(s=='linked' for _,s in first))
            second=link_skills.link_skills(repo,target);self.assertTrue(all(s=='already linked' for _,s in second))
            one=target/'video-director';one.unlink();one.mkdir();(one/'keep.txt').write_text('keep')
            two=target/'video-voiceover';two.unlink();two.symlink_to(root/'other-skills')
            link_skills.link_skills(repo,target)
            self.assertEqual((one/'keep.txt').read_text(),'keep');self.assertEqual(two.readlink(),root/'other-skills')


if __name__ == '__main__': unittest.main(verbosity=2)
