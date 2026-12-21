from pathlib import Path
import os, base64, tempfile, unittest
from unittest.mock import patch, Mock
import numpy as np
import leda


class TestLeda(unittest.TestCase):
    def test_narration(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(
            os.environ, GEMINI_API_KEY=" mock\n"
        ), patch.object(leda.requests, "get") as get, patch.object(
            leda.requests, "post"
        ) as post:
            get.return_value.status_code = 200
            get.return_value.json.return_value = {
                "supportedGenerationMethods": ["generateContent"]
            }
            post.return_value.status_code = 200
            audio = (np.sin(np.arange(24000 * 22) * 0.1) * 8000).astype("<i2")
            post.return_value.json.return_value = {
                "candidates": [
                    {
                        "finishReason": "STOP",
                        "content": {
                            "parts": [
                                {
                                    "inlineData": {
                                        "mimeType": "audio/L16;codec=pcm;rate=24000",
                                        "data": base64.b64encode(audio).decode(),
                                    }
                                }
                            ]
                        },
                    }
                ]
            }
            f = Path(root) / "ses_tam.wav"
            leda.synthesize(["Masal", "Merhaba"], f)
            leda.verify(f, ["Masal", "Merhaba"])
            self.assertEqual(post.call_count, 1)
            self.assertEqual(
                post.call_args.kwargs["json"]["generationConfig"]["speechConfig"][
                    "voiceConfig"
                ]["prebuiltVoiceConfig"]["voiceName"],
                "Leda",
            )
            self.assertEqual(post.call_args.kwargs["headers"]["x-goog-api-key"], "mock")
            self.assertNotIn("mock", f.with_name("leda.json").read_text())
            with self.assertRaises(RuntimeError):
                leda.verify(f, ["Başka"])
            f.write_bytes(b"bad")
            with self.assertRaises(RuntimeError):
                leda.verify(f, ["Masal", "Merhaba"])

    def test_quota_stops(self):
        with patch.dict(os.environ, GEMINI_API_KEY="mock"), patch.object(
            leda, "available", return_value=leda.MODELS[0]
        ), patch.object(
            leda.requests, "post", return_value=Mock(status_code=429)
        ) as post:
            with self.assertRaisesRegex(RuntimeError, "429"):
                leda.synthesize(["masal"], None)
            post.assert_called_once()

    def test_missing_key(self):
        with patch.dict(os.environ, GEMINI_API_KEY=""), patch.object(
            leda.requests, "post"
        ) as post:
            with self.assertRaises(RuntimeError):
                leda.synthesize(["masal"], None)
            post.assert_not_called()
