import unittest
from sync_videos import merge_videos, read_feed


class VideoTests(unittest.TestCase):
    def test_wait_for_matching_title(self):
        rule = {"ghostlane": {"title_any": ["ghostlane", "olcrtc"], "description_any": []}}
        self.assertEqual(merge_videos({}, [{"id": "abcdefghijk", "title": "Other VPN", "description": "", "published": ""}], rule), {})
        entries = [{"id": "abcdefghijk", "title": "GHOSTLANE: настройка", "description": "", "published": ""}]
        self.assertEqual(merge_videos({}, entries, rule)["ghostlane"]["id"], "abcdefghijk")

    def test_binding_survives_rss_window_and_new_video(self):
        existing = {"ghostlane": {"id": "abcdefghijk", "title": "Original Ghostlane"}}
        entries = [{"id": "newvideo123", "title": "Ghostlane update", "description": "", "published": ""}]
        self.assertEqual(merge_videos(existing, entries, {"ghostlane": {"title_any": ["ghostlane"], "description_any": []}}), existing)

    def test_reject_other_channel(self):
        with self.assertRaises(ValueError):
            read_feed(b'<feed xmlns="http://www.w3.org/2005/Atom"/>', "expected")


if __name__ == "__main__":
    unittest.main()
