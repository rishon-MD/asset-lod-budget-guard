import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import asset_guard


def make_minimal_png(path: Path, width: int, height: int) -> None:
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr_len = struct.pack(">I", 13)
    ihdr_tag = b"IHDR"
    ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    path.write_bytes(sig + ihdr_len + ihdr_tag + ihdr_data + b"\x00\x00\x00\x00")


def make_minimal_wav(path: Path, sample_rate: int, bits: int) -> None:
    header = (
        b"RIFF"
        + struct.pack("<I", 36)
        + b"WAVEfmt "
        + struct.pack("<IHHIIHH", 16, 1, 2, sample_rate, sample_rate * 4, 4, bits)
        + b"data"
        + struct.pack("<I", 0)
    )
    path.write_bytes(header)


class TestAssetGuard(unittest.TestCase):
    def test_detects_oversized_png_and_non_pot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_minimal_png(root / "mug_albedo.png", 4096, 4096)
            make_minimal_png(root / "ui_banner.png", 1000, 500)
            (root / "rock.obj").write_text("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n", encoding="utf-8")
            make_minimal_wav(root / "footstep.wav", 96000, 24)

            budget = {
                "max_texture_width": 2048,
                "max_texture_height": 2048,
                "require_power_of_two": True,
                "max_texture_vram_mb": 12.0,
                "max_mesh_triangles": 65000,
                "max_audio_sample_rate": 48000,
            }
            findings = asset_guard.scan_directory(root, budget)
            rules = {(f.file, f.rule) for f in findings}

            self.assertIn(("mug_albedo.png", "texture.dimensions"), rules)
            self.assertIn(("mug_albedo.png", "texture.vram"), rules)
            self.assertIn(("ui_banner.png", "texture.pot"), rules)
            self.assertIn(("footstep.wav", "audio.samplerate"), rules)


if __name__ == "__main__":
    unittest.main()
