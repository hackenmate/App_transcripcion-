"""GUI smoke tests; run with installed Qt. Real engines are tested by probar.bat."""
import os
import tempfile
import time
import unittest
import wave
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QSettings
    from vozlocal.ui import App
    from vozlocal import config
    from vozlocal.engines import Transcript
    from vozlocal.exports import Segment
    HAS_QT = True
except ImportError:
    HAS_QT = False

@unittest.skipUnless(HAS_QT, "Qt not installed")
class UITest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.patches = [
            mock.patch.object(config, "DATA_DIR", root / "data"),
            mock.patch.object(config, "AUDIO_DIR", root / "data" / "audio"),
            mock.patch.object(config, "MODELS_DIR", root / "models"),
            mock.patch("vozlocal.ui.QSettings", return_value=QSettings(str(root/"settings.ini"), QSettings.Format.IniFormat)),
        ]
        for p in self.patches:
            p.start()
        self.app = App()
        self.app.keep_history.setChecked(False)
        self.app.error = mock.Mock()
        self.app.show()
        self.qt.processEvents()

    def tearDown(self):
        if self.app.worker:
            self.app.worker.wait(5000)
            self.qt.processEvents()
        self.app.close()
        self.qt.processEvents()
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def wait_job(self):
        end = time.monotonic() + 5
        while self.app.busy() and time.monotonic() < end:
            self.qt.processEvents()
            time.sleep(.02)
        self.assertFalse(self.app.busy())

    def test_navigation_model_status_and_editor(self):
        self.assertEqual(self.app.heading.text(), "Audio a texto")
        self.assertFalse(self.app.transcribe_btn.isEnabled())
        self.assertIn("pendientes", self.app.model_status.text())
        self.app.transcript.setPlainText("Una prueba")
        self.assertTrue(self.app.save_txt.isEnabled())
        self.app.send_to_voice()
        self.assertEqual(self.app.heading.text(), "Texto a audio")
        self.assertEqual(self.app.text_input.toPlainText(), "Una prueba")
        self.assertFalse(self.app.synth_btn.isEnabled())
        self.app.navigate(3)
        self.assertIn("Whisper", self.app.models_summary.text())

    def test_transcription_worker(self):
        source = Path(self.tmp.name) / "sample.mp3"
        source.write_bytes(b"test")
        with mock.patch.object(config, "whisper_ready", return_value=True):
            self.app.refresh_models()
            self.app.select_file(str(source))
            self.assertTrue(self.app.transcribe_btn.isEnabled())
            self.app.engine.transcribe = mock.Mock(return_value=Transcript("Resultado", [Segment(0, 1, "Resultado")], "es", 1))
            self.app.do_transcribe()
            self.wait_job()
            self.assertEqual(self.app.transcript.toPlainText(), "Resultado")
            self.assertTrue(self.app.save_srt.isEnabled())
            self.app.error.assert_not_called()


    def test_synthesis_worker(self):
        self.app.text_input.setPlainText("Hola")
        def synth(text, voice, speed, output, progress, cancel):
            with wave.open(str(output), "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(16000)
                wav.writeframes(b"\x00\x00" * 1600)
            return output
        with mock.patch.object(config, "voice_ready", return_value=True):
            self.app.refresh_models()
            self.app.engine.synthesize = mock.Mock(side_effect=synth)
            self.app.navigate(1)
            self.assertTrue(self.app.synth_btn.isEnabled())
            self.app.do_synthesize()
            self.wait_job()
            self.assertTrue(self.app.audio_file.is_file())
            self.assertTrue(self.app.export_wav_btn.isEnabled())
