import importlib.util
import unittest

from studio import tasks, read, ASSETS


class Planning(unittest.TestCase):
    def test_opening_brief(self):
        jobs = dict(tasks(read(ASSETS/"episode.json"), read(ASSETS/"models.json")))
        self.assertIn("禁止成品混剪", jobs["script"]["prompt"])
        self.assertIn("结尾明确回答", jobs["script"]["prompt"])


@unittest.skipUnless(importlib.util.find_spec("cv2"), "OpenCV required for editing")
class Recut(unittest.TestCase):
    def test_ranges(self):
        from recut import timeline
        for row in [[1,"clip",2,2], [0,"clip",0,2], [1,"clip",0,1,[721,10,0,0]]]:
            with self.assertRaises(ValueError):
                list(timeline([row]))

    def test_real_cut_lengths(self):
        from recut import timeline, positions
        rows = list(timeline(read(ASSETS/"milk-cuts.json")))
        phases = read(ASSETS/"milk-cadence.json")
        self.assertEqual(rows[-1][1], 93*24)
        for a,b,_,first,stop,_ in rows:
            times = positions(stop-first,b-a,phases.get(str(a)))
            self.assertEqual(len(times), b-a)
            self.assertEqual(times[0], 0)
            self.assertEqual(times[-1], stop-first-1)
            self.assertTrue(all(x < y for x,y in zip(times,times[1:])))

    def test_phase_opt_in(self):
        from recut import positions
        self.assertEqual(list(positions(5,5)), list(range(5)))
        with self.assertRaises(ValueError):
            positions(6,5,[0,.73,2.46,3.24])
        with self.assertRaises(ValueError):
            positions(6,6,[0,2,1])
