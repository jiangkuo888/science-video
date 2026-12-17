import unittest
from unittest.mock import patch

import check_pair
from acceptance import verify_chinese
from studio import ASSETS, read
from word_hook import apply


class Bilingual(unittest.TestCase):
    def test_chinese_hook(self):
        spec = read(ASSETS/"milk-hook-zh.json")
        base = (ASSETS/"base.ass").read_text("utf8")
        output = apply(base, spec)
        words = [line.split("}")[-1] for line in output.splitlines() if line.startswith("Dialogue:")]
        self.assertEqual(words, list("牛奶到底能变出多少种美")+["食？"])
        self.assertEqual(output.count(r"\pos(540,960)"), len(words))
        self.assertNotIn("Impact", output)
        with self.assertRaises(ValueError):
            apply(base, dict(spec, question="牛奶能做14种？"))

    def test_zh_evidence(self):
        data = dict(hook_single_char=True, hook_fixed_center=True, hook_sync="逐字同步",
                    localized_screen=True, terms_check="酪乳读音", natural_speech="改为生日蛋糕")
        verify_chinese(data)
        for field in data:
            with self.subTest(field=field), self.assertRaises(SystemExit):
                verify_chinese({**data,field:None})

    @patch("check_pair.check_version")
    def test_cross_check(self, version):
        for right in [([1], b"zh"), ([1,2], b"en")]:
            version.side_effect = [([1,2], b"en"),right]
            with self.assertRaises(SystemExit):
                check_pair.check_pair("en","zh")
        version.side_effect = [([1,2],b"en"),([1,2],b"zh")]
        check_pair.check_pair("en","zh")
