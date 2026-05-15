from pathlib import Path
import unittest

from moment_lode.analysis import FrameAnalysis, group_clips, normalize_analysis, parse_model_json
from moment_lode.video import build_timestamps


class AnalysisTests(unittest.TestCase):
    def test_parse_model_json_extracts_object(self):
        raw = '```json\n{"interest": 8, "tags": ["rare"]}\n```'
        self.assertEqual(parse_model_json(raw)["interest"], 8)

    def test_normalize_clamps_scores(self):
        item = normalize_analysis(
            '{"interest": 99, "rarity": -2, "description": "x", "tags": "tag"}',
            4.0,
            Path("frame.jpg"),
        )
        self.assertEqual(item.interest, 10.0)
        self.assertEqual(item.rarity, 0.0)
        self.assertEqual(item.tags, ["tag"])

    def test_group_clips_merges_nearby_frames(self):
        analyses = [
            FrameAnalysis(10, "a.jpg", 8, 5, "a", "first", [], ["x"], "review", "{}"),
            FrameAnalysis(14, "b.jpg", 9, 5, "b", "second", [], ["y"], "review", "{}"),
            FrameAnalysis(40, "c.jpg", 4, 5, "c", "low", [], ["z"], "skip", "{}"),
        ]
        clips = group_clips(analyses, threshold=7, clip_pad=2, merge_gap=1)
        self.assertEqual(len(clips), 1)
        self.assertEqual(clips[0].start, 8)
        self.assertEqual(clips[0].end, 16)
        self.assertEqual(clips[0].top_score, 9)
        self.assertEqual(clips[0].tags, ["x", "y"])

    def test_timestamps_are_capped(self):
        self.assertEqual(build_timestamps(100, every_seconds=10, max_frames=3), [1.0, 11.0, 21.0])


if __name__ == "__main__":
    unittest.main()
