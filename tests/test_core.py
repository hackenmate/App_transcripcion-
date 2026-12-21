from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest import TestCase, mock
import os
import sys
import tempfile
import wave

from vozlocal import config
from vozlocal.engines import SpeechEngine, Cancelled
from vozlocal.exports import Segment, timestamp, segments_json, segments_from_json, srt_text, write_text
from vozlocal.history import History


class ExportsTest(TestCase):
    def test_timestamp(self):
        self.assertEqual(timestamp(3661.345), "01:01:01,345")
        self.assertEqual(timestamp(59.9999), "00:01:00,000")
        self.assertEqual(timestamp(-2), "00:00:00,000")

    def test_srt_and_json(self):
        segments = [Segment(0, 1.2, "Buenos días."), Segment(1.3, 2, "¿Cómo estás?")]
        self.assertEqual(segments_from_json(segments_json(segments)), segments)
        self.assertEqual(srt_text(segments), "1\n00:00:00,000 --> 00:00:01,200\nBuenos días.\n\n2\n00:00:01,300 --> 00:00:02,000\n¿Cómo estás?\n")
        self.assertEqual(srt_text([]), "")

    def test_atomic_utf8(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "voz.txt"
            write_text(path, "Canción")
            write_text(path, "Español")
            self.assertEqual(path.read_text(encoding="utf-8"), "Español")
            self.assertEqual([p.name for p in Path(tmp).iterdir()], ["voz.txt"])


class HistoryTest(TestCase):
    def test_crud(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.db"
            history = History(path)
            first = history.add("stt", "entrevista", "Texto uno", segments="[]")
            second = history.add("tts", "hola", "Texto dos", audio="voz.wav")
            self.assertEqual([e.id for e in history.list()], [second,first])
            history.update_text(first,"editado")
            self.assertEqual(history.list("editado")[0].id,first)
            history.delete(second)
            self.assertEqual(len(History(path).list()),1)


class ConfigTest(TestCase):
    def test_missing_local_models(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(config,"MODELS_DIR",Path(tmp)):
            self.assertFalse(config.whisper_ready("base"))
            self.assertFalse(config.voice_ready(config.DEFAULT_VOICE))
            with self.assertRaises(ValueError):
                config.whisper_path("../secret")
            model = config.whisper_path("base")
            model.mkdir(parents=True)
            for name in ("model.bin","config.json","tokenizer.json"):
                (model/name).write_text("test")
            self.assertTrue(config.whisper_ready("base"))
            voice=config.voice_path(config.DEFAULT_VOICE)
            voice.parent.mkdir(parents=True)
            voice.write_text("test")
            self.assertFalse(config.voice_ready(config.DEFAULT_VOICE))
            voice.with_suffix(".onnx.json").write_text("{}")
            self.assertTrue(config.voice_ready(config.DEFAULT_VOICE))


class EnginesTest(TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.engine = SpeechEngine()
        self.messages = []
        self.log = lambda percent, message: self.messages.append((percent,message))
        self.cancel = Event()

    def tearDown(self):
        self.tmp.cleanup()

    def test_offline_environment(self):
        self.assertEqual(os.environ["HF_HUB_OFFLINE"], "1")
        self.assertEqual(os.environ["TRANSFORMERS_OFFLINE"], "1")

    def test_no_missing_model_download(self):
        audio=self.root/"audio.wav"; audio.touch()
        with mock.patch.object(config,"whisper_ready",return_value=False):
            with self.assertRaises(FileNotFoundError):
                self.engine.transcribe(audio,"base","es",self.log,self.cancel)

    def test_transcription_and_local_model(self):
        audio=self.root/"audio.wav"; audio.touch()
        fake_model=mock.Mock()
        fake_model.transcribe.return_value=(
            [SimpleNamespace(start=0,end=1,text=" Hola "),SimpleNamespace(start=1,end=2,text=" mundo.")],
            SimpleNamespace(duration=2,language="es"),
        )
        factory=mock.Mock(return_value=fake_model)
        with mock.patch.dict(sys.modules,{"faster_whisper": SimpleNamespace(WhisperModel=factory)}), mock.patch.object(config,"whisper_ready",return_value=True), mock.patch.object(config,"whisper_path",return_value=self.root/"local"):
            result=self.engine.transcribe(audio,"base","es",self.log,self.cancel)
            self.assertEqual(result.text,"Hola\nmundo.")
            self.assertEqual(result.language,"es")
            self.assertEqual(factory.call_args.args[0],str(self.root/"local"))
            self.assertTrue(factory.call_args.kwargs["local_files_only"])
            self.assertEqual(factory.call_args.kwargs["device"],"cpu")
            self.engine.transcribe(audio,"base","es",self.log,self.cancel)
            factory.assert_called_once()
        self.assertEqual(self.messages[-1][0],100)

    def fake_voice(self):
        voice=mock.Mock()
        chunk=SimpleNamespace(sample_channels=1,sample_width=2,sample_rate=16000,audio_int16_bytes=b"\0\1"*320)
        voice.synthesize.side_effect=lambda *args,**kwargs: iter([chunk,chunk])
        loader=mock.Mock(return_value=voice)
        syn=mock.Mock()
        module=SimpleNamespace(PiperVoice=SimpleNamespace(load=loader),SynthesisConfig=syn)
        return voice,loader,syn,module

    def test_tts_wav_and_speed(self):
        voice,loader,syn,module=self.fake_voice()
        path=self.root/"salida.wav"
        with mock.patch.dict(sys.modules,{"piper_tts":module}), mock.patch.object(config,"voice_ready",return_value=True), mock.patch.object(config,"voice_path",return_value=self.root/"voice.onnx"):
            result=self.engine.synthesize("Hola",config.DEFAULT_VOICE,1.25,path,self.log,self.cancel)
            self.assertEqual(result,path)
            syn.assert_called_with(length_scale=.8)
            with wave.open(str(path),"rb") as wav:
                self.assertEqual(wav.getframerate(),16000)
                self.assertEqual(wav.getnchannels(),1)
                self.assertGreater(wav.getnframes(),640)
            self.assertFalse(path.with_suffix(".part.wav").exists())

    def test_blank_text_and_cancel(self):
        with self.assertRaises(ValueError):
            self.engine.synthesize("   ",config.DEFAULT_VOICE,1,self.root/"x.wav",self.log,self.cancel)
        self.cancel.set()
        with self.assertRaises(Cancelled):
            self.engine.synthesize("hola",config.DEFAULT_VOICE,1,self.root/"x.wav",self.log,self.cancel)

    def test_cancel_partial_wav(self):
        voice,loader,syn,module=self.fake_voice()
        chunk=SimpleNamespace(sample_channels=1,sample_width=2,sample_rate=16000,audio_int16_bytes=b"\0\1"*320)
        def stream(*args, **kwargs):
            yield chunk
            self.cancel.set()
            yield chunk
        voice.synthesize.side_effect=stream
        path=self.root/"output.wav"
        with mock.patch.dict(sys.modules,{"piper_tts":module}), mock.patch.object(config,"voice_ready",return_value=True):
            with self.assertRaises(Cancelled):
                self.engine.synthesize("Hola",config.DEFAULT_VOICE,1,path,self.log,self.cancel)
        self.assertFalse(path.exists())
        self.assertFalse(path.with_suffix(".part.wav").exists())

    def test_empty_synthesis(self):
        voice,loader,syn,module=self.fake_voice()
        voice.synthesize.side_effect=lambda *args,**kwargs: iter([])
        path=self.root/"empty.wav"
        with mock.patch.dict(sys.modules,{"piper_tts":module}), mock.patch.object(config,"voice_ready",return_value=True):
            with self.assertRaisesRegex(RuntimeError,"no produjo audio"):
                self.engine.synthesize("...",config.DEFAULT_VOICE,1,path,self.log,self.cancel)
        self.assertFalse(path.exists())
        self.assertFalse(path.with_suffix(".part.wav").exists())
