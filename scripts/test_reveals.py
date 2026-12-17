import unittest
from acceptance import verify_shots, reveal_template, verify_reveals
from product_check import missing, named
from studio import ASSETS, read, product_card, short_caption
from word_hook import apply


class Reveals(unittest.TestCase):
    def test_english_first(self):
        from studio import check_order
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory() as tmp:
            root = Path(tmp)/"zh-CN"
            ep = dict(language="zh-CN")
            check_order(root, ep, "plan")
            check_order(root, dict(ep,production_scope="zh-only"), "render")
            for action in ("job","render","accept","voice-plan"):
                with self.assertRaises(SystemExit):
                    check_order(root, ep, action, True, "01-voice")

    def test_short_shots_include_edges(self):
        from motion_check import short_shots
        self.assertEqual(short_shots([2,1324,1326,1679],1680), [
            {"first":0,"last":1}, {"first":1324,"last":1325},
            {"first":1679,"last":1679}])
        self.assertEqual(short_shots([30,60],90), [])

    def test_score_tracks_local_onsets(self):
        from reveal_score import score_times
        shots=[dict(seconds=5,product=i+1,reveal=3) for i in range(8)]
        shots[1]["answer_at"]=8.4
        self.assertEqual(score_times(dict(shots=shots)),([0,3,8.4,13,18,23,28,33,38],40))
        with self.assertRaises(ValueError):
            score_times(dict(shots=shots[:-1]))
        shots[1]["answer_at"]=10
        with self.assertRaises(ValueError):
            score_times(dict(shots=shots))

    def test_whole_take(self):
        from studio import whole_voice,check_order
        ep=dict(language="zh-CN",production_scope="zh-only",voice="明亮",
                shots=[dict(seconds=4,say="泡软后沥干。"),dict(seconds=3,say="过几天，就长出了黄豆芽！")])
        req=whole_voice(ep,dict(model="seed-audio-1.0"))
        self.assertEqual(req["parameters"]["duration"],7)
        self.assertTrue(req["prompt"].endswith("泡软后沥干。\n过几天，就长出了黄豆芽！"))
        with self.assertRaises(SystemExit):
            whole_voice(ep,dict(model="seed-audio-1.5"))
        with self.assertRaises(SystemExit):
            check_order(ASSETS,ep,"job",True,"01-voice")

    def test_voice_proof(self):
        from acceptance import proof
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            ep=dict(language="zh-CN",storyboards=["board.png"])
            for name in ["board.png","narration.mp3","voice-request.json","take.bin","narration.wav"]:
                (root/name).write_bytes(b"original")
            with self.assertRaises(SystemExit):
                proof(root,ep)
            ep["voice_source"]="take.bin"
            self.assertIn("narration.wav",proof(root,ep))
            (root/"narration.wav").write_bytes(b"edited")
            with self.assertRaises(SystemExit):
                proof(root,ep)
            with self.assertRaises(SystemExit):
                proof(root,dict(ep,voice_source="narration.wav"))

    def test_caption_leaves_name_to_card(self):
        for say, label, expected in [("过几天，就长出了黄豆芽！","黄豆芽","过几天，就长出了"),
                                     ("Number eight: soy burger!","Soy burger","Number eight")]:
            self.assertEqual(short_caption(dict(product=1,say=say,label=label)),expected)

    def test_ingredient_and_late_answer_do_not_count(self):
        titles = [dict(food="Yogurt",start=33.86,end=35.1)]
        text = ("1\n00:00:31,000 --> 00:00:32,000\nAdd yogurt cultures.\n\n"
                "2\n00:00:33,800 --> 00:00:34,800\nAnd it thickens.\n\n"
                "3\n00:00:38,000 --> 00:00:39,000\nGreek yogurt.")
        self.assertEqual(missing(titles,text),["Yogurt"])
        self.assertEqual(missing(titles,text.replace("And it thickens","That's yogurt")),[])
        self.assertFalse(named("Butter","Traditional buttermilk!"))

    def test_audio_evidence(self):
        shot = dict(seconds=5,product=1,name="Whipped cream",reveal=3)
        row = dict(shot=1,checked_at=3.5,passed=True,sync="whisk lifts",physics="stable peak",
                   continuity="same bowl",retest="reviewed lift",spoken_at=3.6,
                   spoken_quote="Whipped cream!",names_result=True, pause=True, slower=True,
                   stressed=True, voice="Beat before whipped, stress cream",
                   title_check="Clear of whisk on phone", prominent=True, synced=True)
        def check(**changes):
            verify_shots(dict(shot_checks=[{**row,**changes}],mix_check="heard",open_issues=[]),[shot])
        check()
        for changes in (dict(spoken_quote="That peak stays put."),dict(spoken_at=1),dict(names_result=False),
                        dict(pause=False),dict(slower=False),dict(stressed=False),dict(voice=""),
                        dict(prominent=False),dict(synced=False),dict(title_check="")):
            with self.assertRaises(SystemExit):
                check(**changes)

    def test_each_reveal_requires_its_own_review(self):
        shots = [dict(product=1,name="毛豆"),dict(product=0),dict(product=2,name="黄豆芽")]
        rows = reveal_template(shots, draft=True)
        self.assertEqual([r["shot"] for r in rows], [1,3])
        for r in rows:
            r.update(process="采收" if r["shot"]==1 else "萌发", wording="完整读出"+r["name"])
        verify_reveals(dict(reveal_checks=rows), shots, True)
        for bad in [[], rows[:1], rows[::-1], [rows[0], dict(rows[1],wording="")]]:
            with self.assertRaises(SystemExit):
                verify_reveals(dict(reveal_checks=bad), shots, True)
        with self.assertRaises(SystemExit):
            verify_reveals(dict(reveal_checks=rows), shots, False)
        for r in rows:
            r.update(pause=True, slower=True, stressed=True, voice=r["name"]+"前留出半拍")
        verify_reveals(dict(reveal_checks=rows), shots, False)
        for field in ("pause","slower","stressed","voice"):
            with self.assertRaises(SystemExit):
                verify_reveals(dict(reveal_checks=[rows[0],dict(rows[1],**{field:False})]), shots, False)

    def test_emphasized_card(self):
        card = product_card(3,5,dict(product=2,label="Soybean sprouts"),True)
        self.assertIn(r"SOYBEAN\NSPROUTS",card)
        self.assertIn(r"\fscx108",card)
        self.assertIn(r"\fscx100",card)
        self.assertNotIn("/ 08",card)
        self.assertIn("黄豆芽",product_card(3,5,dict(product=2,label="黄豆芽"),False))

    def test_no_stacking(self):
        base = (ASSETS/"base.ass").read_text("utf8")
        spec = read(ASSETS/"milk-hook.json")
        output = apply(base+"\nDialogue: 1,0:00:00.00,0:00:03.66,Speech,,0,0,0,,old\n",spec)
        rows = [line.split(",",4) for line in output.splitlines() if line.startswith("Dialogue:")]
        self.assertNotIn(",,old",output)
        self.assertEqual(len(rows),13)
        self.assertEqual(output.count(r"\pos(540,960)"),13)
        self.assertTrue(all(a[2]==b[1] for a,b in zip(rows,rows[1:])))
        with self.assertRaises(ValueError):
            apply(base,dict(spec,frames=[0,1]))
