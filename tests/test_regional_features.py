"""Anonymous regressions for observed route labels, map landmarks and word-anchored audio."""
import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/video-director/scripts'))
import area_context as C
import area_guide as A
import area_pipeline as P
import regional_features as R
import vrew_align as V
sys.path.insert(0,str(Path(__file__).resolve().parent))
import test_area_pipeline as fixtures


class RegionalFeatures(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.AreaFixture();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.cfg=self.f.cfg;self.evidence=self.f.evidence

    def observed(self):
        self.cfg['map_route_policy']='observed_labels_no_geometry'
        for row in self.evidence['branches']:row['naver_walk']['minutes']=2
        self.f.save('evidence.json',self.evidence)

    def test_provider_numbers_require_actual_navigation_minutes(self):
        self.cfg['map_route_policy']='observed_labels_no_geometry'
        self.assertTrue(R.evidence_errors(self.cfg,self.evidence))
        self.observed();self.assertEqual(R.evidence_errors(self.cfg,self.evidence),[])
        for bad in [0,-2,True,float('nan'),float('inf')]:
            self.evidence['branches'][0]['naver_walk']['minutes']=bad
            self.assertTrue(R.evidence_errors(self.cfg,self.evidence))

    def test_provider_origin_exit_cannot_change(self):
        self.observed();self.evidence['branches'][0]['naver_walk']['exit']='7'
        self.assertTrue(any('station context' in x for x in R.evidence_errors(self.cfg,self.evidence)))

    def test_unknown_route_policy_blocks(self):
        self.cfg['map_route_policy']='naver_numbers_on_osm_line'
        self.assertTrue(R.evidence_errors(self.cfg,self.evidence))

    def test_large_route_difference_detected_small_noise_accepted(self):
        facts=C.contextual_facts(A,self.cfg)
        self.assertEqual(R.route_discrepancies(facts,self.evidence),[])
        facts['branches'][0]['walk']['metres']=600
        self.assertEqual(R.route_discrepancies(facts,self.evidence),['north'])

    def test_provider_labels_never_reuse_osm_route_or_walkshed(self):
        self.observed();facts=C.contextual_facts(A,self.cfg)
        for L in self.cfg['langs']:
            scene={'layers':[{'type':'route','line':[[0,0],[1,1]]},{'type':'glow'},{'type':'label','text':'coverage'},
                             {'type':'label','sy':1515,'text':'OSM estimates'}]}
            for b in facts['branches']:
                scene['layers'].append({'type':'card','rows':[{'text':b['g']+'   Test'},{'text':'partner'},{'text':'old route'}]})
            R.route_labels(A,scene,facts,self.cfg,{L:{'cover_note':'coverage','date_label':'test date'}},L)
            self.assertFalse(any(x['type'] in ('route','glow') for x in scene['layers']))
            rows=[r['text'] for x in scene['layers'] for r in x.get('rows',[])]
            self.assertTrue(all('Naver' in x for x in rows if '20m' in x))
            self.assertEqual(sum('20m' in x for x in rows),2)

    def test_storage_hours_and_ties_survive_station_chooser(self):
        facts=C.contextual_facts(A,self.cfg);self.cfg['service']='storage';self.cfg['voice_inputs']={'EN':{}}
        scene={'layers':[{'type':'card','sy':900,'h':550,'pad':44,'rows':[{'text':'Choose','size':58}]+[{'text':str(i),'size':46} for i in range(3)]},
                         {'type':'label','text':'Screenshot','sy':864}]}
        R.storage_chooser(A,scene,facts,self.cfg,{'EN':{'pick_t':'Choose','shot':'Screenshot'}},'EN',[0,2,4,8,12,16])
        card=scene['layers'][0];text=' '.join(x['text'] for x in card['rows'])
        self.assertIn('A / B',text);self.assertIn('10:00–20:00',text)
        self.assertIn('early drop-off',text);self.assertIn('late pickup',text)
        self.assertLess(card['sy']+card['h'],1350)
        self.assertLess(scene['layers'][1]['sy'],864)

    def test_delivery_never_gets_storage_earliest_latest_claims(self):
        scene={'layers':[{'type':'card','sy':900,'h':400,'rows':[{'text':'Choose','size':58}]}]};old=copy.deepcopy(scene)
        R.storage_chooser(A,scene,C.contextual_facts(A,self.cfg),self.cfg,{'EN':{'pick_t':'Choose','shot':'Screenshot'}},'EN',[0,2,4,8,12,16])
        self.assertEqual(scene,old)

    def test_comparison_reframes_all_station_exits_above_card(self):
        facts=C.contextual_facts(A,self.cfg)
        scene={'camera':[dict(t=0,x=0,y=0,mpp=1),dict(t=13,x=0,y=0,mpp=1),dict(t=17,x=0,y=0,mpp=1)],
               'layers':[dict(type='card',sx=60,sy=747,w=960,h=575,rows=[dict(text='Choose by station',size=58)]),
                         dict(type='label',text='Save',sx=990,sy=710)]}
        before=copy.deepcopy(scene['camera'][0])
        R.comparison_layout(A,scene,facts,self.cfg,{'EN':{'pick_t':'Choose by station','shot':'Save'}},'EN',[0,2,4,8,12,16])
        self.assertEqual(scene['camera'][0],before)
        proj=A.M.Proj(facts['station']['lat'],facts['station']['lon'])
        for camera in scene['camera'][1:]:
            for point in facts['branches']+list(facts['exits'].values()):
                x,y=proj(point['lat'],point['lon'])
                sx=540+(x-camera['x'])/camera['mpp'];sy=960-(y-camera['y'])/camera['mpp']
                self.assertGreaterEqual(sx,170);self.assertLessEqual(sx,910)
                self.assertGreaterEqual(sy,159);self.assertLessEqual(sy,608)
        prompt=scene['layers'][1]
        self.assertGreater(prompt['sy'],747)
        self.assertLess(prompt['sx'],1020)

    def test_dense_primary_points_are_reported_without_hiding_a_store(self):
        facts=C.contextual_facts(A,self.cfg)
        close=copy.deepcopy(facts['branches'][0]);close.update(id='third',g='C',lat=close['lat']+.00001)
        facts['branches'].append(close)
        scene={'camera':[dict(t=13,x=0,y=0,mpp=1)],
               'layers':[dict(type='card',sx=60,sy=747,w=960,h=575,rows=[dict(text='Choose',size=58)])]}
        R.comparison_layout(A,scene,facts,self.cfg,{'EN':{'pick_t':'Choose','shot':'Save'}},'EN',[0,2,4,8,12,16])
        warnings=scene['comparison_review']
        self.assertTrue(any(w['branches']==['A','C'] for w in warnings))
        self.assertEqual(len(facts['branches']),3)

    def test_single_station_without_context_does_not_change_layout(self):
        facts=C.contextual_facts(A,self.cfg);cfg=copy.deepcopy(self.cfg);cfg.pop('station_contexts')
        scene={'camera':[dict(t=13,x=0,y=0,mpp=1)],'layers':[]};old=copy.deepcopy(scene)
        R.comparison_layout(A,scene,facts,cfg,{'EN':{}},'EN',[0,2,4,8,12,16])
        self.assertEqual(scene,old)

    def test_reviewed_access_warning_survives_provider_geometry_removal(self):
        self.observed();facts=C.contextual_facts(A,self.cfg)
        self.cfg['route_access_note']={'EN':'Route includes stairs; check before rolling bags.'}
        scene={'layers':[dict(type='route')],'camera':[]}
        R.route_labels(A,scene,facts,self.cfg,{'EN':{'cover_note':'coverage'}},'EN')
        R.access_note(A,scene,self.cfg,'EN',[0,2,5,9,13,17])
        self.assertEqual(len(scene['layers']),1)
        self.assertIn('stairs',scene['layers'][0]['text'])
        self.assertGreater(scene['layers'][0]['in'],2)
        self.assertLess(scene['layers'][0]['out'],5)

    def landmark(self):
        osm=P.load(self.cfg['osm']);next(e for e in osm['elements'] if e['id']==3)['tags']={'name':'Test Hotel'};self.f.save('osm.json',osm)
        self.cfg['landmarks']=[dict(id='hotel',kind='hotel',osm_type='node',osm_id=3,name={L:'Hotel · Test' for L in self.cfg['langs']})]
        source=copy.deepcopy(self.evidence['sources'][0]);source.update(id='landmark',kind='landmark_live')
        self.evidence['sources'].append(source);self.evidence['landmarks']=[dict(id='hotel',identity='matched_name_and_address',name_ko='Test Hotel',address='test road',source='landmark')]
        self.f.save('evidence.json',self.evidence)
        return osm

    def test_landmark_needs_live_source_and_identity(self):
        self.landmark();self.assertEqual(P.gate(self.cfg,self.evidence),[])
        self.evidence['landmarks'][0]['identity']='name_only'
        self.assertTrue(any('landmark identity' in x for x in P.gate(self.cfg,self.evidence)))

    def test_changed_landmark_source_is_not_accepted(self):
        self.landmark();Path(self.evidence['sources'][-1]['artifact']).write_text('changed')
        self.assertTrue(any('source changed' in x for x in P.gate(self.cfg,self.evidence)))

    def test_missing_geometry_does_not_invent_a_location(self):
        osm=self.landmark();item=self.cfg['landmarks'][0];item['osm_id']=999
        with self.assertRaises(ValueError):R.landmark_point(item,osm)

    def test_landmark_keeps_true_anchor_and_avoids_primary_markers(self):
        self.landmark();facts=C.contextual_facts(A,self.cfg)
        scene={'camera':[{'t':0,'x':0,'y':400,'mpp':1},{'t':20,'x':0,'y':400,'mpp':1}],
               'layers':[{'type':'pin','x':100,'y':-100,'in':0,'out':20}]}
        for L in self.cfg['langs']:
            view=copy.deepcopy(scene);R.landmarks(A,view,facts,self.cfg,L,[0,2,5,9,13,17])
            labels=[x for x in view['layers'] if x.get('landmark_id')]
            self.assertTrue(labels)
            point=R.landmark_point(self.cfg['landmarks'][0],P.load(self.cfg['osm']))[0]
            x,y=A.M.Proj(facts['station']['lat'],facts['station']['lon'])(*point)
            for label in labels:
                self.assertAlmostEqual(label['x'],x);self.assertAlmostEqual(label['y'],y)
                self.assertNotIn(label['fill'],['#FFC700','#1F8F4E'])
                self.assertTrue(label['dx'] or label['dy'])

    def test_landmark_name_mismatch_blocks_rendering(self):
        self.landmark();self.evidence['landmarks'][0]['name_ko']='Different Hotel';self.f.save('evidence.json',self.evidence)
        with self.assertRaisesRegex(ValueError,'name mismatch'):
            R.landmarks(A,{'layers':[],'camera':[]},C.contextual_facts(A,self.cfg),self.cfg,'EN',[0,2,5,9,13,17])


class WordAnchors(unittest.TestCase):
    def setUp(self):
        self.rows=['A longer first sentence.','B short.','C done.']
        self.cues=[(0,10,' '.join(self.rows))]
        self.words=[dict(text=t,start=a,end=b) for t,a,b in zip(self.rows,[0,7,8.5],[6.4,7.8,10])]
        self.segments=[[.1,2],[2.3,6.4],[7,7.8],[8.5,9.8]]

    def test_uneven_merged_cues_follow_word_anchor_not_character_ratio(self):
        rows,audit=V.align(self.cues,self.rows,self.words,self.segments)
        self.assertAlmostEqual(rows[0][1],6.7);self.assertAlmostEqual(rows[1][1],8.15)
        self.assertTrue(all(x['method']=='word_anchor_and_native_pause' for x in audit))

    def test_mismatched_words_block_instead_of_guessing(self):
        self.words[1]['text']='Another branch'
        with self.assertRaisesRegex(ValueError,'differ'):V.align(self.cues,self.rows,self.words,self.segments)

    def test_no_real_pause_near_anchor_blocks(self):
        with self.assertRaisesRegex(ValueError,'no real pause'):V.align(self.cues,self.rows,self.words,[[.1,9.8]])

    def test_existing_raw_cue_boundaries_are_preserved(self):
        cues=[(0,6.6,self.rows[0]),(6.7,8.2,self.rows[1]),(8.3,10,self.rows[2])]
        cut,audit=V.align(cues,self.rows,self.words,self.segments)
        self.assertEqual(cut,cues);self.assertTrue(all(x['method']=='raw_cue_boundary' for x in audit))

    def test_boundary_inside_one_word_is_not_called_exact(self):
        words=[dict(text=' '.join(self.rows),start=0,end=10)]
        with self.assertRaisesRegex(ValueError,'inside one Vrew word'):V.align(self.cues,self.rows,words,self.segments)



class AuditClock(unittest.TestCase):
    def setUp(self):
        import tempfile
        from voice_timing import timing
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        audio=self.root/'audio';audio.write_bytes(b'fixture')
        out=self.root/'rows.srt';out.write_text('1\n00:00:00,000 --> 00:00:03,000\nAlpha\n\n2\n00:00:03,000 --> 00:00:06,000\nBeta\n')
        receipt=self.root/'audit.json'
        rows=[dict(start=0,end=3,text='Alpha'),dict(start=3,end=6,text='Beta')]
        receipt.write_text(json.dumps(dict(method='vrew_words_and_native_pauses_v1',inputs={'audio':dict(path=str(audio),sha256=V.sha(audio))},output=dict(path=str(out),sha256=V.sha(out)),rows=rows)))
        self.files=dict(audio=str(audio),alignment=str(receipt))
        self.clock=timing([dict(text='Alpha',shots=[0,0]),dict(text='Beta',shots=[1,1])],[(0,3,'Alpha'),(3,6,'Beta')],hold={1:.5})
    def test_unchanged_target_clock_passes(self):self.assertTrue(V.verify_audit(self.files,self.clock))
    def test_target_audio_shift_rejected(self):
        self.clock['lines'][1]['start']+=3;self.clock['lines'][1]['end']+=3
        with self.assertRaisesRegex(ValueError,'target voice'):V.verify_audit(self.files,self.clock)
    def test_map_chapter_shift_rejected(self):
        self.clock['starts'][1]-=.5
        with self.assertRaisesRegex(ValueError,'map section'):V.verify_audit(self.files,self.clock)
    def test_source_change_rejected(self):
        Path(self.files['audio']).write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'audio changed'):V.verify_audit(self.files,self.clock)
    def test_edited_playback_rate_rejected(self):
        import zipfile
        project=self.root/'edited.vrew'
        with zipfile.ZipFile(project,'w') as z:z.writestr('project.json',json.dumps(dict(transcript=dict(clips=[dict(words=[dict(type=0,text='Alpha',duration=3,playbackRate=1.2)])]))))
        with self.assertRaisesRegex(ValueError,'playback rate'):V.vrew_words(project)

if __name__=='__main__':unittest.main(verbosity=2)
