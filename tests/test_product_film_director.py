"""Portable regression tests for the independent product-film-director skill."""
from fractions import Fraction
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT
SCRIPTS = SKILL / 'scripts'
ASSETS = SKILL / 'assets'
SPEC = importlib.util.spec_from_file_location('film_plan', SCRIPTS/'plan.py')
plan = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(plan)


def shot(name, **kwargs):
    return dict(id=name, intent='确认变化', action='按下', **kwargs)


def cli(script, *args, code=0):
    p = sp.run([sys.executable, '-B', str(SCRIPTS/script), *map(str, args)],
               capture_output=True, text=True)
    if p.returncode != code:
        raise AssertionError((p.returncode, p.stderr[:480], p.stdout[:200]))
    return json.loads(p.stdout) if p.stdout else p.stderr


class DirectoryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name).resolve()/'job'
        self.work.mkdir()

    def compile(self, shots, **kwargs):
        return plan.compile_plan(dict(title='Test', shots=shots, **kwargs), self.work)[0]

    def save(self, **kwargs):
        p = self.work/'plan.json'
        p.write_text(json.dumps(dict(title='Test', **kwargs)), encoding='utf-8')
        return p


class Timeline(DirectoryTest):
    def test_fractional_beats_round_boundaries_without_drift(self):
        parts = [shot(str(i), beats=1) for i in range(89)]
        p = self.compile(parts, bpm=127)
        for i, s in enumerate(p['shots']):
            self.assertEqual(s['start'], round(Fraction(i*1800, 127)))
            self.assertEqual(s['end'], round(Fraction((i+1)*1800, 127)))
        self.assertNotEqual(p['frames'], 89*round(1800/127))

    def test_cross_cut_voice_and_order(self):
        p = self.compile([shot('A', seconds=.5), shot('B', frames=11)],
                         cues=[dict(frame=19, track='sfx', label='落点'),
                               dict(shot='A', offset=10, frames=14, track='vo', label='完整句子')])
        self.assertEqual([(c['frame'],c['end']) for c in p['cues']], [(10,24),(19,20)])
        self.assertEqual(p['frames'], 26)
        self.assertIn('## 完整旁白稿\n\n完整句子\n\n## 声音时间点',plan.board(p))

    def test_bad_shots(self):
        for parts in [[], [shot('s',frames=0)], [shot('s',seconds=.001)],
                      [shot('s',seconds=True)], [shot('s',beats=2)],
                      [shot('s',frames=1.5)], [shot('s',frames=1,seconds=1)],
                      [shot('s',frames=1),shot('s',seconds=1)],
                      [shot('s',frames=1,sources=['unseen'])], [shot('s',frames=1,move='???')]]:
            with self.subTest(parts=parts), self.assertRaises(ValueError):
                self.compile(parts)

    def test_bad_cue_locations(self):
        for at in [dict(frame=10),dict(frame=-1),dict(shot='A',offset=10),
                   dict(shot='Z'),dict(frame=1,shot='A'),dict(frame=9,frames=2)]:
            with self.subTest(at=at), self.assertRaises(ValueError):
                self.compile([shot('A',frames=10)],cues=[dict(track='vo',label='字',**at)])

    def test_proof_status(self):
        source = dict(x=dict(kind='missing', note='待确认'))
        args = dict(title='Test', shots=[shot('A',frames=10,sources=['x'])], sources=source)
        self.assertEqual(plan.compile_plan(args,self.work)[0]['pending'], ['A'])
        with self.assertRaises(ValueError):
            plan.compile_plan(args,self.work,require_sources=True)
        source['x']['kind']='concept'
        result = plan.compile_plan(args,self.work,require_sources=True)[0]
        self.assertIn('纯演绎', result['notes'][-1])
        self.assertIn('本次预演为静音', plan.board(result))
        source['x']['kind']='provided'
        self.assertFalse(plan.compile_plan(args,self.work)[0]['pending'])

    def test_reject_parent_absolute_and_symlink(self):
        target = self.work.parent/'outside.jpg'
        target.write_bytes(b'private')
        link=self.work/'linked.jpg'
        link.symlink_to(target)
        for name in ['../outside.jpg', str(target), link.name, 'https://example.test/x', 'bad.txt']:
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.compile([shot('s',frames=2,sources=['x'])],
                             sources={'x':dict(kind='provided',note='check',image=name)})

    def test_no_html_injection_or_project_supplied_code(self):
        msg='</script><script>leave()</script>'
        src=self.save(shots=[shot('A',frames=15,copy=msg)],paint='untrusted.js')
        out=self.work/'out'
        cli('plan.py',src,'--out',out)
        data=(out/'animatic.html').read_text()
        self.assertNotIn(msg,data)
        self.assertIn('const customPaint=null;',data)
        self.assertIn('\\u003c/script>',data)
        self.assertNotIn('untrusted.js', data)
        self.assertEqual(json.loads((out/'timing.json').read_text())['shots'][0]['copy'],msg)
        self.assertIn('同名',cli('plan.py',src,'--out',out,code=2))
        self.assertEqual((out/'animatic.html').read_text(),data)

    def test_bundled_study(self):
        out=self.work/'study'
        info=cli('plan.py', ASSETS/'example.json','--out',out,'--paint',ASSETS/'selection.js','--require-sources')
        self.assertEqual((info['frames'],info['seconds'],info['shots']), (240,8,4))
        html=(out/'animatic.html').read_text()
        self.assertIn('function paintShot(',html)
        self.assertNotIn('/*PLAN_DATA*/',html)
        self.assertNotIn('/*SHOT_PAINTER*/',html)
        if shutil.which('node'):
            sp.run(['node','--check'],text=True,check=True,input=html.split('<script>')[-1].split('</script>')[0])

    def test_document_links_are_local_or_absolute_urls(self):
        for f in [SKILL/'SKILL.md', *sorted((SKILL/'references').glob('*.md'))]:
            for ref in re.findall(r'\]\(([^)]+)\)',f.read_text(encoding='utf-8')):
                if not ref.startswith('https://'):
                    target=(f.parent/ref).resolve()
                    self.assertTrue(SKILL in target.parents and target.is_file(), ref)


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'requires FFmpeg')
class Media(DirectoryTest):
    def fixture(self,name,hz):
        # A calibration tone and one plain frame on a short timeline. No music or customer data.
        path=self.work/name
        sp.run(['ffmpeg','-v','error','-n','-f','lavfi','-i','color=c=blue:s=96x54:r=10:d=1.2',
                '-f','lavfi','-i',f'sine=frequency={hz}:duration=1.2:sample_rate=48000',
                '-c:v','mpeg4','-c:a','aac',str(path)],check=True)
        return path

    def test_decode_timing_peaks_and_unchanged_track(self):
        film = self.fixture('a.mp4',400)
        other = self.fixture('b.mp4',750)
        src = self.save(size=[96,54],fps=10,shots=[shot('one',frames=12)])
        cli('plan.py',src,'--out',self.work/'out')
        timing=self.work/'out/timing.json'
        result=cli('check.py',film,'--audio','required','--timing',timing,'--match-master',
                   '--sheet',self.work/'contact.jpg','--report',self.work/'report.json',
                   '--same-audio',film,'--same-video',other)
        self.assertTrue(result['ok'] and result['same_audio']['match'] and result['same_video']['match'])
        self.assertEqual(result['video']['frames'],12)
        self.assertEqual(result['sheet_frames'],[6])
        self.assertEqual(result['manual_review'][0]['review'],'identical_thumbnails')
        self.assertIsInstance(result['audio']['true_peak_dbtp'],float)
        self.assertEqual(result,json.loads((self.work/'report.json').read_text()))
        self.assertFalse(cli('check.py',film,'--same-audio',other,code=1)['same_audio']['match'])
        self.assertFalse(cli('check.py',film,'--audio','absent',code=1)['ok'])
        changed=json.loads(timing.read_text())
        changed['size']=[192,108]
        (self.work/'large.json').write_text(json.dumps(changed))
        self.assertTrue(cli('check.py',film,'--timing',self.work/'large.json')['ok'])
        self.assertFalse(cli('check.py',film,'--timing',self.work/'large.json','--match-master',code=1)['ok'])


if __name__=='__main__':
    unittest.main()
