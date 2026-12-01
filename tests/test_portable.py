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
        s=copy.deepcopy(SAMPLE); s['max_sec']=60; self.assertTrue(validate(s))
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
class Check(unittest.TestCase):
    def test_target_outside_timeline(self):
        with tempfile.TemporaryDirectory() as td:
            p=pathlib.Path(td); draft={'id':'test','duration':1000000,'canvas_config':{'width':1080,'height':1920},'materials':{'stickers':[{'id':'m'}]},'tracks':[{'type':'sticker','segments':[{'material_id':'m','target_timerange':{'start':900000,'duration':200000}}]}]}; (p/'draft_info.json').write_text(json.dumps(draft)); (p/'draft_meta_info.json').write_text(json.dumps({'draft_fold_path':td})); r=subprocess.run([sys.executable,'-I',str(S/'check.py'),td],capture_output=True,text=True); self.assertNotEqual(r.returncode,0); self.assertIn('invalid target range',r.stdout)
if __name__=='__main__': unittest.main(verbosity=2)
