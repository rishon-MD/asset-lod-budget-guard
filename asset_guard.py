#!/usr/bin/env python3
"""
AssetGuard — Zero-dependency game asset pipeline validator.
Inspects PNG, TGA, DDS, OBJ, glTF/GLB, and WAV headers against studio budgets.
Made by Rishon — free to use with credit.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, asdict
import json
from pathlib import Path
import struct
import sys
from typing import Any


@dataclass
class Finding:
    severity: str   # "ERROR" | "WARN"
    file: str
    rule: str
    message: str


def is_power_of_two(n: int) -> bool:
    return n > 0 and (n & (n - 1)) == 0


def estimate_vram_mb(width: int, height: int, bpp: float = 8.0, mipmaps: bool = True) -> float:
    # bpp=8 corresponds to BC7 / DXT5 (~1 byte per pixel); RGBA8 = 32 bpp
    raw_bytes = width * height * (bpp / 8.0)
    if mipmaps:
        raw_bytes *= 1.3333
    return raw_bytes / (1024.0 * 1024.0)


def inspect_png(path: Path) -> tuple[int, int] | None:
    with path.open("rb") as f:
        header = f.read(24)
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        return None
    w, h = struct.unpack(">II", header[16:24])
    return w, h


def inspect_tga(path: Path) -> tuple[int, int] | None:
    with path.open("rb") as f:
        header = f.read(18)
    if len(header) < 18:
        return None
    w, h = struct.unpack("<HH", header[12:16])
    return (w, h) if w > 0 and h > 0 else None


def inspect_dds(path: Path) -> tuple[int, int] | None:
    with path.open("rb") as f:
        header = f.read(20)
    if len(header) < 20 or header[:4] != b"DDS ":
        return None
    h, w = struct.unpack("<II", header[12:20])
    return w, h


def inspect_wav(path: Path) -> tuple[int, int, int] | None:
    with path.open("rb") as f:
        header = f.read(44)
    if len(header) < 36 or header[:4] != b"RIFF" or header[8:12] != b"WAVE":
        return None
    channels, sample_rate = struct.unpack("<HI", header[22:28])
    bits_per_sample = struct.unpack("<H", header[34:36])[0]
    return channels, sample_rate, bits_per_sample


def inspect_obj_triangles(path: Path) -> int:
    tris = 0
    with path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            if line.startswith("f "):
                verts = len(line.split()) - 1
                if verts >= 3:
                    tris += verts - 2
    return tris


def inspect_gltf_triangles(path: Path) -> int:
    if path.suffix.lower() == ".glb":
        with path.open("rb") as f:
            header = f.read(20)
            if len(header) < 20 or header[:4] != b"glTF":
                return 0
            chunk_len, chunk_type = struct.unpack("<II", header[12:20])
            if chunk_type != 0x4E4F534A:  # "JSON"
                return 0
            doc = json.loads(f.read(chunk_len).decode("utf-8"))
    else:
        doc = json.loads(path.read_text(encoding="utf-8"))

    accessors = doc.get("accessors", [])
    total_tris = 0
    for mesh in doc.get("meshes", []):
        for prim in mesh.get("primitives", []):
            idx_acc = prim.get("indices")
            if idx_acc is not None and 0 <= idx_acc < len(accessors):
                total_tris += accessors[idx_acc].get("count", 0) // 3
            else:
                pos_acc = prim.get("attributes", {}).get("POSITION")
                if pos_acc is not None and 0 <= pos_acc < len(accessors):
                    total_tris += accessors[pos_acc].get("count", 0) // 3
    return total_tris


def scan_directory(root: Path, budget: dict[str, Any]) -> list[Finding]:
    findings: list[Finding] = []
    ignore_dirs = set(budget.get("ignore_dirs", []))

    max_w = int(budget.get("max_texture_width", 2048))
    max_h = int(budget.get("max_texture_height", 2048))
    req_pot = bool(budget.get("require_power_of_two", True))
    max_vram_mb = float(budget.get("max_texture_vram_mb", 12.0))
    max_tris = int(budget.get("max_mesh_triangles", 65000))
    max_sr = int(budget.get("max_audio_sample_rate", 48000))

    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in ignore_dirs for part in path.parts):
            continue

        rel = str(path.relative_to(root))
        ext = path.suffix.lower()

        if ext in {".png", ".tga", ".dds"}:
            dims = inspect_png(path) if ext == ".png" else (inspect_tga(path) if ext == ".tga" else inspect_dds(path))
            if dims is None:
                findings.append(Finding("WARN", rel, "texture.header", "Could not parse texture dimensions"))
                continue
            w, h = dims
            if w > max_w or h > max_h:
                findings.append(Finding("ERROR", rel, "texture.dimensions", f"{w}x{h} exceeds max {max_w}x{max_h}"))
            if req_pot and (not is_power_of_two(w) or not is_power_of_two(h)):
                findings.append(Finding("WARN", rel, "texture.pot", f"{w}x{h} is not power-of-two"))
            vram = estimate_vram_mb(w, h, bpp=8.0)
            if vram > max_vram_mb:
                findings.append(Finding("ERROR", rel, "texture.vram", f"Est. BC7+mips VRAM {vram:.2f} MB > {max_vram_mb:.2f} MB"))

        elif ext in {".obj", ".gltf", ".glb"}:
            tris = inspect_obj_triangles(path) if ext == ".obj" else inspect_gltf_triangles(path)
            if tris > max_tris:
                findings.append(Finding("ERROR", rel, "mesh.triangles", f"{tris:,} triangles exceeds budget of {max_tris:,}"))

        elif ext == ".wav":
            wav = inspect_wav(path)
            if wav:
                _, sr, bits = wav
                if sr > max_sr:
                    findings.append(Finding("WARN", rel, "audio.samplerate", f"Sample rate {sr} Hz exceeds {max_sr} Hz"))
                if bits > 24:
                    findings.append(Finding("WARN", rel, "audio.bitdepth", f"{bits}-bit WAV is oversized for runtime audio"))

    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate game asset dimensions, triangle counts, and VRAM budgets.")
    parser.add_argument("target", help="Directory containing game assets")
    parser.add_argument("--config", help="Path to budget JSON config")
    parser.add_argument("--strict", action="store_true", help="Treat warnings as failures")
    parser.add_argument("--json", action="store_true", help="Output JSON report")
    parser.add_argument("--github-annotations", action="store_true", help="Emit GitHub Actions PR annotations")
    args = parser.parse_args()

    target = Path(args.target)
    if not target.exists():
        print(f"Target path does not exist: {target}", file=sys.stderr)
        return 2

    budget: dict[str, Any] = {}
    if args.config:
        budget = json.loads(Path(args.config).read_text(encoding="utf-8"))

    findings = scan_directory(target, budget)
    errors = sum(1 for f in findings if f.severity == "ERROR")
    warns = sum(1 for f in findings if f.severity == "WARN")

    if args.json:
        print(json.dumps({"errors": errors, "warnings": warns, "findings": [asdict(f) for f in findings]}, indent=2))
    else:
        for f in findings:
            if args.github_annotations:
                level = "error" if f.severity == "ERROR" else "warning"
                print(f"::{level} file={f.file},title={f.rule}::{f.message}")
            else:
                print(f"[{f.severity}] {f.file} ({f.rule}): {f.message}")
        print(f"\nAssetGuard scan complete: {errors} error(s), {warns} warning(s).")

    if errors > 0 or (args.strict and warns > 0):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
