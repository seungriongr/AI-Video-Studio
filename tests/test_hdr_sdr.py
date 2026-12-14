"""Anonymous Mode A color-preparation regressions; no user media or accounts."""
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'skills/video-director/scripts'))
import hdr_sdr as H


class Metadata(unittest.TestCase):
    def hdr(self, transfer='arib-std-b67'):
        return dict(color_transfer=transfer,color_primaries='bt2020',color_space='bt2020nc')
    def test_hlg_and_pq_are_distinct_supported_inputs(self):
        self.assertEqual(H.classify(self.hdr()),'HLG')
        self.assertEqual(H.classify(self.hdr('smpte2084')),'PQ')
    def test_sdr_is_not_tone_mapped_again(self):
        self.assertEqual(H.classify(dict(color_transfer='bt709',color_primaries='bt709',color_space='bt709')),'SDR')
    def test_unknown_matrix_or_transfer_requires_review(self):
        for stream in [{},dict(color_transfer='arib-std-b67',color_primaries='bt709'),self.hdr('unknown'),dict(color_transfer='bt709',color_primaries='bt709',color_space='bt2020nc')]:
            with self.assertRaises(ValueError): H.classify(stream)
    def test_dolby_requires_matching_compatible_base(self):
        s=self.hdr();s['side_data_list']=[dict(side_data_type='DOVI configuration record',dv_profile=8,bl_present_flag=1,dv_bl_signal_compatibility_id=4)]
        self.assertEqual(H.classify(s),'HLG')
        s['side_data_list'][0]['dv_profile']=5
        with self.assertRaises(ValueError):H.classify(s)
        s['side_data_list'][0]['dv_profile']=8;s['color_transfer']='smpte2084'
        with self.assertRaises(ValueError):H.classify(s)
    def test_parameters_are_explicit_not_metadata_guesses(self):
        self.assertIn('hable',H.tone_filter());self.assertIn('peak=10',H.tone_filter())
        for bad in [0,-1,True,float('nan'),float('inf')]:
            with self.assertRaises(ValueError):H.tone_filter(peak=bad)
    def test_mode_b_cannot_invoke_route_preparation(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/'output'
            with self.assertRaisesRegex(ValueError,'Mode A only'):H.prepare('missing',dest,mode='B')
            self.assertFalse(dest.exists())


FF=shutil.which('ffmpeg');FP=shutil.which('ffprobe')
@unittest.skipUnless(FF and FP,'ffmpeg/ffprobe unavailable')
class Media(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.hdr=self.root/'hdr.mp4';self.sdr=self.root/'sdr.mp4'
        for path,trc,prim,matrix in [(self.hdr,'arib-std-b67','bt2020','bt2020nc'),(self.sdr,'bt709','bt709','bt709')]:
            subprocess.run([FF,'-v','error','-f','lavfi','-i','testsrc2=size=64x96:rate=30:duration=0.4',
                '-vf',f'setparams=color_primaries={prim}:color_trc={trc}:colorspace={matrix}:range=limited',
                '-pix_fmt','yuv420p','-c:v','libx264','-preset','ultrafast','-threads','1','-color_range','tv','-color_trc',trc,'-color_primaries',prim,'-colorspace',matrix,'-n',str(path)],check=True)
        for path,expected in [(self.hdr,'HLG'),(self.sdr,'SDR')]:
            metadata=H.probe(path,FP)['streams'][0]
            self.assertEqual(H.classify(metadata),expected,metadata)
        self.spec=dict(sources=[dict(path=str(p),durationUs=400000,width=64,height=96) for p in [self.hdr,self.sdr]],
            shots=[dict(file=0,src=0,dur=.3,speed=1,volume=0),dict(file=1,src=0,dur=.3,speed=1,volume=0)],
            texts=[dict(text='Synthetic caption',shot=0,x=0,y=0,scale=.5)],arrows=[],stickers=[],graphics=[])
        self.path=self.root/'input.json';self.path.write_text(json.dumps(self.spec));self.before={p:H.sha(p) for p in [self.hdr,self.sdr,self.path]}
    def run_prepare(self,dest='new',**kwargs):
        return H.prepare(self.path,self.root/dest,mode='A',ffmpeg=FF,ffprobe=FP,**kwargs)
    def test_real_hdr_cut_sdr_passthrough_and_timing(self):
        result=self.run_prepare();out=json.loads(result.read_text());graded=out['sources'][out['shots'][0]['file']]
        self.assertEqual(H.classify(H.probe(graded['path'],FP)['streams'][0]),'SDR')
        self.assertEqual(out['shots'][1],self.spec['shots'][1])
        self.assertEqual(out['texts'],self.spec['texts'])
        self.assertEqual([s['dur'] for s in out['shots']],[.3,.3])
        self.assertEqual(out['shots'][0]['src'],0)
        self.assertEqual({p:H.sha(p) for p in self.before},self.before)
        receipt=json.loads((result.parent/'receipt.json').read_text())
        self.assertEqual(receipt['status'],'prepared_not_visually_approved')
        # Idempotence: already-normalized sources are passed through unchanged.
        again=H.prepare(result,self.root/'second',mode='A',ffmpeg=FF,ffprobe=FP)
        self.assertEqual(json.loads(again.read_text()),out)
    def test_hdr_speed_is_baked_without_moving_voice_or_graphics(self):
        self.spec['shots'][0].update(src=.1,dur=.1,speed=2)
        self.spec['voice']={'path':str(self.root/'unread-voice.wav'),'durationUs':200000,
            'volume':.7,'segments':[{'at':.1,'src':0,'dur':.1,'text':'Synthetic'}]}
        # Validation requires a file, not a new TTS call; source audio is outside this helper.
        (self.root/'unread-voice.wav').write_bytes(b'unchanged fixture')
        self.spec['graphics']=[]
        self.path.write_text(json.dumps(self.spec))
        result=self.run_prepare();out=json.loads(result.read_text())
        self.assertEqual(out['voice'],self.spec['voice'])
        self.assertEqual(out['shots'][0]['speed'],1)
        self.assertEqual(out['shots'][0]['dur'],.1)
        graded=H.probe(out['sources'][out['shots'][0]['file']]['path'],FP)['streams'][0]
        self.assertEqual(int(graded['nb_frames']),3)

    def test_fractional_frame_window_keeps_exact_timeline_duration(self):
        self.spec['shots'][0]['dur']=.11
        self.path.write_text(json.dumps(self.spec))
        result=self.run_prepare();out=json.loads(result.read_text())
        self.assertEqual(out['shots'][0]['dur'],.11)
        graded=H.probe(out['sources'][out['shots'][0]['file']]['path'],FP)['streams'][0]
        self.assertEqual(int(graded['nb_frames']),4)
        self.assertGreaterEqual(float(graded['duration']),.11)

    def test_existing_output_refuses_without_rewriting(self):
        result=self.run_prepare();before=H.sha(result)
        with self.assertRaisesRegex(ValueError,'already exists'):self.run_prepare()
        self.assertEqual(H.sha(result),before)
    def test_ambience_is_never_silently_dropped(self):
        self.spec['shots'][0]['volume']=.15;self.path.write_text(json.dumps(self.spec))
        with self.assertRaisesRegex(ValueError,'ambience'):self.run_prepare()
        self.assertFalse((self.root/'new').exists())
    def test_failed_encoder_has_no_final_spec(self):
        with self.assertRaises(subprocess.CalledProcessError):
            H.prepare(self.path,self.root/'failure',mode='A',ffmpeg=shutil.which('false'),ffprobe=FP)
        self.assertFalse((self.root/'failure/spec.json').exists())
        self.assertEqual(json.loads((self.root/'failure/receipt.json').read_text())['status'],'failed_no_final_spec')

if __name__=='__main__':
    if '--require-media-tools' in sys.argv:
        sys.argv.remove('--require-media-tools')
        if not (FF and FP):sys.exit('Required ffmpeg/ffprobe missing')
    unittest.main(verbosity=2)
