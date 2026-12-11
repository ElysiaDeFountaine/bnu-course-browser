"""Offline course-catalog regression tests. Run with python3 scripts/test_build.py."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from build import BuildError, build


class CatalogTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.site = self.root / "_site"
        web = self.root / "web"
        web.mkdir()
        (web / "index.html").write_text("<script>__PRESET_RELEASE_JSON__</script>", encoding="utf-8")
        (web / "shared.js").write_text("// fixture", encoding="utf-8")
        self.file = self.root / "data/秋季/2024级__示例学院__示例专业.json"

    def write_source(self, rows, semester="测试学期", path=None):
        path = path or self.file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"internal": "fixture-only",
                                    "data": {"xnxq": semester, "jslist": rows}}), encoding="utf-8")

    def test_add_edit_and_remove_last_source(self):
        empty = build(self.root)
        self.assertEqual(empty["items"], [])
        self.write_source([{"kcmc": "课程甲", "skbjdm": "TEST"}, {"kcmc": "课程甲", "skbjdm": "TEST"}])
        before = build(self.root)
        self.assertEqual((before["items"][0]["count"], before["items"][0]["classCount"]), (2, 1))
        self.write_source([{"kcmc": "课程乙"}])
        after = build(self.root)
        self.assertEqual(before["items"][0]["key"], after["items"][0]["key"])
        self.assertNotEqual(before["items"][0]["revision"], after["items"][0]["revision"])
        self.assertNotEqual(before["url"], after["url"])
        self.assertFalse((self.site / before["url"]).exists())
        self.file.unlink()
        self.assertEqual(build(self.root), empty)

    def test_empty_or_broken_file_reports_path_and_preserves_good_release(self):
        self.write_source([{"kcmc": "课程"}])
        previous = build(self.root)
        for body in ('{"data":{"xnxq":"秋季","jslist":[]}}', '{invalid', '{"data":{"jslist":[null]}}'):
            with self.subTest(body=body):
                self.file.write_text(body, encoding="utf-8")
                with self.assertRaises(BuildError) as e:
                    build(self.root)
                self.assertIn(str(self.file.relative_to(self.root)), str(e.exception))
                self.assertEqual(json.loads((self.site / "preset-manifest.json").read_bytes()), previous)

    def test_duplicate_cohort_reports_both_files_but_other_semester_is_allowed(self):
        other = self.root / "data/春季/2024级示例学院示例专业.json"
        self.write_source([{"kcmc": "课程甲"}])
        self.write_source([{"kcmc": "课程乙"}], path=other)
        with self.assertRaises(BuildError) as e:
            build(self.root)
        for path in (self.file, other):
            self.assertIn(str(path.relative_to(self.root)), str(e.exception))
        self.write_source([{"kcmc": "课程乙"}], semester="另一学期", path=other)
        self.assertEqual(len(build(self.root)["items"]), 2)

    def test_published_files_whitelist_safe_embedded_json_and_hash(self):
        self.write_source([{"kcmc": "课程甲", "unpublished": "fixture-only"}], semester="测试</script>&学期")
        release = build(self.root)
        asset = self.site / release["url"]
        self.assertEqual({p.name for p in self.site.iterdir()},
                         {"index.html", "shared.js", "preset-manifest.json", asset.name})
        self.assertEqual(hashlib.sha256(asset.read_bytes()).hexdigest(), release["catalogHash"])
        self.assertEqual(json.loads(asset.read_bytes())["batches"][0]["records"], [{"kcmc": "课程甲"}])
        html = (self.site / "index.html").read_text(encoding="utf-8")
        self.assertEqual(html.count("</script>"), 1)
        self.assertEqual(json.loads(html[len("<script>"):-len("</script>")]), release)
        for p in self.site.iterdir():
            self.assertNotIn(b"fixture-only", p.read_bytes())


if __name__ == "__main__":
    unittest.main()
