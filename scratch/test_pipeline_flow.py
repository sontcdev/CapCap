import os
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

# Ensure app, ui, and root are on sys.path
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.abspath("."))
sys.path.insert(0, os.path.abspath("app"))
sys.path.insert(0, os.path.abspath("ui"))

class TestFullPipelineFlow(unittest.TestCase):
    def setUp(self):
        # Create a mock GUI object
        self.gui = MagicMock()
        self.gui.workspace_root = os.path.abspath(".")
        self.gui._pipeline_active = False
        self.gui._pipeline_step = "idle"
        self.gui.current_segments = []
        self.gui.current_translated_segments = []
        self.gui.transcript_text.toPlainText.return_value = ""
        self.gui.translated_text.toPlainText.return_value = ""
        self.gui.get_output_mode_key.return_value = "both"
        self.gui.get_source_language_code.return_value = "zh"
        self.gui.get_target_language_code.return_value = "vi"
        self.gui.is_ai_polish_enabled.return_value = True
        self.gui.format_to_srt = lambda segs: "\n\n".join(
            f"{i+1}\n00:00:00,000 --> 00:00:02,000\n{s.get('text', '')}"
            for i, s in enumerate(segs)
        )
        self.gui.parse_srt = lambda text: [
            {"index": 1, "start": 0.0, "end": 2.0, "text": "Hello"}
        ]

    def test_pipeline_transitions(self):
        from ui.controllers.pipeline_controller import PipelineController
        controller = PipelineController(self.gui)

        # 1. Test pipeline_advance("translation") starts voiceover
        self.gui._pipeline_active = True
        self.gui.get_output_mode_key.return_value = "both"
        controller.pipeline_advance("translation")
        self.assertEqual(self.gui._pipeline_step, "voiceover")
        self.gui.run_voiceover.assert_called_once()

        # 2. Test pipeline_advance("voiceover") starts preview
        controller.pipeline_advance("voiceover")
        self.assertEqual(self.gui._pipeline_step, "preview")
        self.gui.preview_video.assert_called_once()

        # 3. Test pipeline_advance("preview") marks pipeline done
        with patch.object(controller, "pipeline_done") as mock_done:
            controller.pipeline_advance("preview")
            mock_done.assert_called_once()

    def test_subtitle_controller_nonblocking_in_pipeline(self):
        from ui.controllers.subtitle_controller import SubtitleController
        sub_ctrl = SubtitleController(self.gui)

        with tempfile.TemporaryDirectory() as tmpdir:
            src_srt = os.path.join(tmpdir, "my_video_original.srt")
            with open(src_srt, "w", encoding="utf-8") as f:
                f.write("1\n00:00:01,000 --> 00:00:03,000\n你好\n\n")

            dummy_vid = os.path.join(tmpdir, "my_video.mp4")
            with open(dummy_vid, "w") as f:
                f.write("dummy video")

            self.gui.last_original_srt_path = src_srt
            self.gui.last_imported_original_srt = src_srt
            self.gui.video_path_edit.text.return_value = dummy_vid
            self.gui._pipeline_active = True

            translated_text = "1\n00:00:01,000 --> 00:00:03,000\nXin chào\n\n"
            
            with patch("PySide6.QtWidgets.QMessageBox.information") as mock_msg:
                sub_ctrl.on_translation_finished(translated_text, None)
                # Ensure no modal popup appeared because _pipeline_active is True
                mock_msg.assert_not_called()

            # Verify pipeline advance was called
            self.gui._pipeline_advance.assert_called_with("translation")

            # Verify co-located output file was created
            expected_vi_srt = os.path.join(tmpdir, "my_video_vi.srt")
            self.assertTrue(os.path.isfile(expected_vi_srt), f"Expected {expected_vi_srt} to exist")
            with open(expected_vi_srt, "r", encoding="utf-8") as f:
                content = f.read()
            self.assertIn("Xin chào", content)

    def test_progress_dialog_stages(self):
        from ui.controllers.pipeline_controller import PipelineController
        controller = PipelineController(self.gui)
        with patch("ui.controllers.pipeline_controller.PipelineProgressDialog") as mock_dlg_cls:
            mock_dlg = MagicMock()
            mock_dlg_cls.return_value = mock_dlg
            controller._setup_progress_dialog()
            # Verify steps configured: ai_process, voiceover, preview
            steps_added = [call[0][0] for call in mock_dlg.add_step.call_args_list]
            self.assertEqual(steps_added, ["ai_process", "voiceover", "preview"])

    def test_run_all_pipeline_starts_translation(self):
        from ui.controllers.pipeline_controller import PipelineController
        controller = PipelineController(self.gui)
        with tempfile.TemporaryDirectory() as tmpdir:
            vid = os.path.join(tmpdir, "vid.mp4")
            srt = os.path.join(tmpdir, "vid_original.srt")
            with open(vid, "w") as f: f.write("video")
            with open(srt, "w", encoding="utf-8") as f: f.write("1\n00:00:00,000 --> 00:00:02,000\nHello\n")

            self.gui.video_path_edit.text.return_value = vid
            self.gui.transcript_text.toPlainText.return_value = "1\n00:00:00,000 --> 00:00:02,000\nHello\n"
            self.gui.import_original_srt.return_value = True

            with patch("ui.controllers.pipeline_controller.PipelineController._setup_progress_dialog"), \
                 patch("worker_adapters.TranslationWorker") as mock_worker_cls:
                mock_worker = MagicMock()
                mock_worker_cls.return_value = mock_worker
                controller.run_all_pipeline(video_path=vid, transcript_path=srt)

                self.assertTrue(self.gui._pipeline_active)
                self.assertEqual(self.gui._pipeline_step, "translation")
                mock_worker.start.assert_called_once()

    def test_auto_detect_candidate_srt(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            video_path = os.path.join(tmpdir, "sample_vid.mp4")
            candidate_srt = os.path.join(tmpdir, "sample_vid_original.srt")
            with open(video_path, "w") as f: f.write("fake video")
            with open(candidate_srt, "w", encoding="utf-8") as f: f.write("1\n00:00:00,000 --> 00:00:01,000\nTest\n")

            v_dir = os.path.dirname(os.path.abspath(video_path))
            base = os.path.splitext(os.path.basename(video_path))[0]
            found = None
            for candidate in (f"{base}_original.srt", f"{base}.srt", "original.srt"):
                c_path = os.path.join(v_dir, candidate)
                if os.path.isfile(c_path):
                    found = c_path
                    break
            self.assertEqual(found, candidate_srt)

if __name__ == "__main__":
    unittest.main()
