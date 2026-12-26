import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import numpy as np
from verislam.__main__ import main
from verislam.checks import audit
from verislam.core import fit, match, read_tum, compare
from pilot.repair import grid
from pilot.run import experiment
from pilot.impact import measure

ROOT = Path(__file__).resolve().parents[1]
FILES = [ROOT/'examples'/(stem+'.txt') for stem in ('reference','baseline','candidate')]


def invoke(*args):
    output = io.StringIO()
    with patch('sys.argv',['verislam',*map(str,args)]), redirect_stdout(output):
        code = main()
    return code, json.loads(output.getvalue())


class Tests(unittest.TestCase):
    def test_snapshot(self):
        self.assertEqual(experiment(),json.loads((ROOT/'results/pilot.json').read_text()))

    def test_grid(self):
        self.assertEqual(grid(),json.loads((ROOT/'results/repair.json').read_text()))

    def test_impact(self):
        report = json.loads(json.dumps(measure()))
        self.assertEqual(report, json.loads((ROOT/'results/impact.json').read_text()))
        self.assertAlmostEqual(report['match']['rmse_m'], 0.36*np.sqrt(5)/6)
        self.assertEqual(len(report['match_linear']['pairs']),5)

    def test_boundary(self):
        self.assertEqual(match([1],[1.01],0.01),[(0,0)])
        self.assertEqual(match([0.1,0.3],[0.2],0.1),[(0,0)])

    def test_precision(self):
        self.assertEqual(match(['1700000000.000000001'],['1700000000.000000002'],'0'),[])

    def test_bad_time(self):
        for stamps in ([1,1],[2,1],['bad'],[float('nan')]):
            with self.assertRaises(ValueError):
                match(stamps,[1],1)
        with self.assertRaises(ValueError):
            match([1],[1],-1)

    def test_rigid(self):
        results = audit('rigid',lambda x,y: fit(x,y)[0])
        self.assertTrue(all(r['status']=='pass' for r in results))

    def test_scale(self):
        a = np.vstack((np.eye(3),-np.eye(3)))
        err, s = fit(a*1.1,a,'sim3')
        self.assertAlmostEqual(err,0)
        self.assertAlmostEqual(s,1/1.1)
        self.assertAlmostEqual(fit(a*1.1,a)[0],0.1)

    def test_degenerate(self):
        for a in (np.zeros((4,3)),np.zeros((2,3)),np.arange(15).reshape(5,3)):
            with self.assertRaises(ValueError):
                fit(a,a)

    def test_bad_pose(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp)/'test.txt'
            for content in ('','0 1', '1 nan 0 0 0 0 0 1', '1 0 0 0 0 0 0 0'):
                f.write_text(content)
                with self.assertRaises(ValueError):
                    read_tum(f)

    def test_pairing_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp)/'test.txt'
            f.write_text(FILES[2].read_text().replace('1.01 ', '1.02 '))
            result = compare(*FILES[:2],f)
            self.assertIsNone(result['delta_m'])
            self.assertEqual(result['status'],'review_pairing')
            f.write_text(FILES[2].read_text().replace('1.01 ', '1.010 '))
            self.assertEqual(compare(*FILES[:2],f)['status'],'comparable')

    def test_cli(self):
        code, result = invoke('compare',*FILES)
        self.assertEqual(code,0)
        self.assertAlmostEqual(result['delta_m'],0.134164079)
        self.assertEqual(invoke('compare',*FILES,'--max-increase','0.05')[0],1)
        self.assertEqual(invoke('compare',*FILES,'--tolerance','-1')[0],2)

    def test_hooks(self):
        self.assertEqual(invoke('audit','match','verislam.core:match')[0],0)
        self.assertEqual(invoke('audit','match','pilot.candidates:match_sorted')[0],1)
        self.assertEqual(invoke('audit','error','verislam.core:match')[0],2)
        self.assertEqual(audit('error', lambda *_: float('nan'))[0]['status'],'inconclusive')
