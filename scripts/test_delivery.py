import tempfile
import unittest
from pathlib import Path

from check_delivery import check


class Delivery(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.args, self.links = [], []
        for lang in ("中文", "英文"):
            files = [Path(temp.name, lang + suffix) for suffix in ("final", "download")]
            for file in files:
                file.write_bytes(lang.encode())
            url = "https://my.feishu.cn/file/" + str(len(self.links))
            self.args.append([url, *files])
            self.links.append(dict(type="url", text=lang + "版下载", link=url))
        self.table = [["期号", "视频网盘链接"], ["S", self.links]]

    def test_moved_column_and_row(self):
        values = [["备注", "视频网盘链接", "发布时间", "期号"], [], ["", self.links[::-1], "", "S"]]
        self.assertEqual(check(values, "S", *self.args), check(self.table, "S", *self.args))

    def test_swapped_language_links(self):
        self.links[0]["link"], self.links[1]["link"] = self.links[1]["link"], self.links[0]["link"]
        with self.assertRaises(ValueError):
            check(self.table, "S", *self.args)

    def test_login_page_instead_of_video(self):
        self.args[1][2].write_bytes(b"<html>Login</html>")
        with self.assertRaises(ValueError):
            check(self.table, "S", *self.args)

    def test_ambiguous_episode(self):
        with self.assertRaises(ValueError):
            check(self.table + [self.table[1]], "S", *self.args)

    def test_reused_local_file(self):
        self.args[0][2] = self.args[0][1]
        with self.assertRaises(ValueError):
            check(self.table, "S", *self.args)
