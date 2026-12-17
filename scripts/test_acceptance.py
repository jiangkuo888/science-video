"""Offline regression tests. No model requests, rendering or media files."""
import unittest
import json
import tempfile
from pathlib import Path
from acceptance import verify, verify_shots, review, AXES


def sample():
    return dict(audience="Weekend breakfast regulars", opening="Egg on a griddle",
                opening_subject="One egg in the pan", opening_motion="The white turns opaque as the camera moves closer.",
                opening_continuous=True, opening_cutaways=[],
                main_question="How many ways can you cook an egg?", question_at=.2,
                payoff="Five different ways.", payoff_at=27, question_link="Count the five cooking methods.",
                contrast="A spatula slips under the white", recognize_at=.3, action_at=.7,
                familiar=True, knowledge=True, visual=True,
                beats=[dict(at=t, discovery=f"fact {i}", before=f"start {i}",
                            action=f"change {i}", after=f"end {i}", link=f"detail {i}")
                       for i,t in enumerate([4,9,15,21,27])])


class Acceptance(unittest.TestCase):
    def test_rough_cut(self):
        row = dict(shot=1, checked_at=2, sync="Pour with verb", physics="Stream falls",
                   continuity="Same bowl", retest="No spill at exit", passed=True)
        record = dict(shot_checks=[row], mix_check="Speech clear over water", open_issues=[])
        shots = [dict(seconds=3)]
        verify_shots(record, shots)
        for change in [dict(shot_checks=[]), dict(open_issues=["spill"]), dict(mix_check="")]:
            with self.assertRaises(SystemExit):
                verify_shots({**record, **change}, shots)
        for change in [dict(physics=""), dict(passed=False), dict(checked_at=3), dict(retest="")]:
            with self.assertRaises(SystemExit):
                verify_shots(dict(record, shot_checks=[{**row, **change}]), shots)

    def test_no_opening_montage(self):
        for key, value in [('opening_subject',''), ('opening_motion',''),
                           ('opening_continuous', False), ('opening_cutaways',None),
                           ('opening_cutaways',[1.25, 2.75])]:
            with self.subTest(key=key), self.assertRaises(SystemExit):
                verify(dict(sample(), **{key:value}),30)

    def test_unanswered_or_late_question(self):
        for key, value in [('main_question','Eggs.'), ('question_at',2),
                           ('payoff',''), ('payoff_at',5), ('question_link','')]:
            with self.subTest(key=key), self.assertRaises(SystemExit):
                verify(dict(sample(), **{key:value}),30)

    def test_second_pass_and_changed_assets(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            ep = dict(storyboards=["board.png"], shots=[dict(seconds=30)])
            (root/"episode.json").write_text(json.dumps(ep))
            for name in ("board.png","narration.mp3"):
                (root/name).write_bytes(b"v1")
            review(root,ep,create=True)
            path = root/"plan-review.json"
            data = json.loads(path.read_text(encoding="utf8"))
            data.update(sample())
            def run():
                path.write_text(json.dumps(data),encoding="utf8")
                review(root,ep)
            with self.assertRaises(SystemExit):
                run()
            data["second_pass"] = {key:dict(finding=key+" issue",decision=key+" fix",
                                            retest=key+" check") for key in AXES}
            data["second_pass"]["open_issues"] = ["pending"]
            with self.assertRaises(SystemExit):
                run()
            data["second_pass"]["open_issues"] = []
            run()
            for name in ("board.png","narration.mp3"):
                (root/name).write_bytes(b"v2")
                with self.assertRaises(SystemExit):
                    run()
                (root/name).write_bytes(b"v1")

    def test_plan_is_not_final(self):
        data=sample()
        self.assertEqual(verify(data,30),5)
        with self.assertRaises(SystemExit):
            verify(data,30,True)

    def test_three_vetoes(self):
        for k in ("familiar","knowledge","visual"):
            with self.subTest(k=k), self.assertRaises(SystemExit):
                verify(dict(sample(), **{k: False}),30)

    def test_weak_opening_and_gaps(self):
        for t in ([9,12,15,21,27],[4,9,18,21,27],[4,9,15,21],[4,8,12,16,20]):
            data=sample()
            data["beats"]=[dict(b,at=n) for b,n in zip(data["beats"],t)]
            with self.subTest(t=t), self.assertRaises(SystemExit):
                verify(data,30)

    def test_duplicated_evidence(self):
        for keys in (("discovery",),("before","action","after")):
            data=sample()
            for k in keys:
                data["beats"][1][k]=data["beats"][0][k]
            with self.assertRaises(SystemExit):
                verify(data,30)

    def test_filename_only_is_insufficient(self):
        with self.assertRaises(SystemExit):
            verify(dict(sample(),recognize_at=2),30)
        data=sample()
        data["beats"][2]["link"]=""
        with self.assertRaises(SystemExit):
            verify(data,30)


if __name__=="__main__":
    unittest.main()
