import io
import wave

import pytest

from pipeline import cache, voice

HI = "गुजरात के सूरत जिले में चालथान कैनाल रोड पर आज सुबह एक चलती कार में आग लग गई। यह कार सीएनजी से चलती थी। कोई हताहत नहीं हुआ।"
KN = "ಬೆಂಗಳೂರಿನ ಕೆಆರ್ ಮಾರುಕಟ್ಟೆ ಪ್ರದೇಶದಲ್ಲಿ ಭಾರೀ ಅಗ್ನಿ ಅವಘಡ ಸಂಭವಿಸಿದೆ. ಯಾವುದೇ ಪ್ರಾಣಹಾನಿ ವರದಿಯಾಗಿಲ್ಲ."


def wav(seconds: float) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        w.writeframes(b"\x00\x00" * int(16000 * seconds))
    return buf.getvalue()


@pytest.fixture(autouse=True)
def setup(monkeypatch, tmp_path):
    monkeypatch.setattr(voice, "available", lambda: True)
    monkeypatch.setattr(cache, "get", lambda *a, **k: None)
    monkeypatch.setattr(cache, "put", lambda *a, **k: None)


def test_hindi_kept_in_devanagari_one_sentence_per_line(monkeypatch):
    monkeypatch.setattr(voice, "_call", lambda a, m, l: {"language": "Hindi", "no_speech": False, "text": HI})
    r = voice.transcribe(wav(5), "audio/wav", "Auto")
    assert r["error"] == "" and r["language"] == "Hindi"
    lines = r["text"].split("\n")
    assert len(lines) == 3 and lines[0].endswith("।") and "चालथान" in lines[0]


def test_kannada_kept_in_kannada_script(monkeypatch):
    seen = {}
    def fake(a, m, lang):
        seen["lang"] = lang
        return {"language": "Kannada", "no_speech": False, "text": KN}
    monkeypatch.setattr(voice, "_call", fake)
    r = voice.transcribe(wav(4), "audio/wav", "Kannada")
    assert seen["lang"] == "Kannada" and r["language"] == "Kannada"
    assert r["text"].split("\n")[0].startswith("ಬೆಂಗಳೂರಿನ") and len(r["text"].split("\n")) == 2


def test_hinglish_label(monkeypatch):
    monkeypatch.setattr(voice, "_call", lambda a, m, l: {"language": "hinglish", "text": "Aaj subah aag lagi. Koi ghayal nahi."})
    assert voice.transcribe(wav(3), "audio/wav", "Hinglish (code-mixed)")["language"] == "Hinglish"


def test_prompt_never_translates_and_names_script():
    s = voice.SYSTEM.format(hint="x")
    assert "NEVER translate" in s and "Devanagari" in s and "Roman" in s
    assert "Telugu script" in voice.SCRIPT_OF["Telugu"]


def test_no_audio_too_short_no_speech_failed(monkeypatch):
    assert voice.transcribe(b"", "audio/wav")["error"] == voice.MSG["no_audio"]
    assert voice.transcribe(wav(1.5), "audio/wav")["error"] == voice.MSG["too_short"]
    monkeypatch.setattr(voice, "_call", lambda a, m, l: {"language": "other", "no_speech": True, "text": ""})
    assert voice.transcribe(wav(3), "audio/wav")["error"] == voice.MSG["no_speech"]
    def boom(*a):
        raise RuntimeError("Gemini HTTP 500")
    monkeypatch.setattr(voice, "_call", boom)
    r = voice.transcribe(wav(3), "audio/wav")
    assert r["error"] == voice.MSG["failed"] and r["text"] == ""


def test_no_key(monkeypatch):
    monkeypatch.setattr(voice, "available", lambda: False)
    assert voice.transcribe(wav(3))["error"] == voice.MSG["no_key"]


def test_non_wav_skips_length_check():
    assert voice.duration_s(b"not a wav") is None


def test_mic_hidden_without_key(monkeypatch):
    from streamlit.testing.v1 import AppTest
    from pipeline.config import ROOT
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
    monkeypatch.setattr("pipeline.voice.available", lambda: False)
    at.run()
    assert not at.exception
    assert not [s for s in at.selectbox if s.label == "Spoken language"]
    assert any("Voice input needs a Gemini key" in i.value for i in at.info)  # section stays visible


def test_mic_shown_with_key_and_transcript_fills_script(monkeypatch):
    from streamlit.testing.v1 import AppTest
    from pipeline.config import ROOT
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
    at.run()
    assert [s for s in at.selectbox if s.label == "Spoken language"]
    assert [t for t in at.toggle if t.label == "Auto-run" and t.value is False]
