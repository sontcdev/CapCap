import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from ui.controllers.subtitle_controller import SubtitleController


class OriginalSourceTests(unittest.TestCase):
    @patch.dict("os.environ", {"OPENAI_PROVIDER": "memora"})
    @patch("ui.controllers.subtitle_controller.TranslationWorker")
    def test_memora_reads_original_file_even_with_a_different_editor_preview(self, worker):
        original = "7\n00:00:00,000 --> 00:00:00,200\n<i>Gateway</i>\n"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "video_original.srt"
            path.write_text(original, encoding="utf-8-sig")
            gui = Mock(
                last_original_srt_path=str(path), translation_thread=None,
                current_translated_segments=[], _pipeline_active=False,
            )
            gui.ensure_current_project.return_value = None
            gui.transcript_text.toPlainText.return_value = "stale preview"
            controller = SubtitleController(gui)
            controller._show_translation_progress = Mock()
            controller.run_translation()

        self.assertEqual(worker.call_args.args[0], original)

    @patch.dict("os.environ", {"OPENAI_PROVIDER": "memora"})
    @patch("ui.controllers.subtitle_controller.TranslationWorker")
    def test_unreadable_original_stops_before_translation(self, worker):
        with tempfile.TemporaryDirectory() as directory:
            gui = Mock(last_original_srt_path=str(Path(directory) / "missing_original.srt"),
                       translation_thread=None)
            controller = SubtitleController(gui)
            controller.run_translation()
        gui.show_error.assert_called_once()
        worker.assert_not_called()

    def test_original_writer_preserves_short_pause(self):
        from app.engines.subtitle_adapter import SubtitleAdapter
        from translation.srt_utils import parse_srt

        cues = [
            {"start": 0.0, "end": 0.2, "text": "First"},
            {"start": 0.25, "end": 1.1, "text": "Second"},
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "video_original.srt"
            SubtitleAdapter().generate_srt(cues, str(path), max_gap_ms=0.0)
            original = parse_srt(path.read_text(encoding="utf-8"), preserve_headers=True)

        self.assertEqual([cue["srt_header"] for cue in original], [
            ("1", "00:00:00,000 --> 00:00:00,200"),
            ("2", "00:00:00,250 --> 00:00:01,100"),
        ])
