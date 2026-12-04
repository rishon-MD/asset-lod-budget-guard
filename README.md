# AssetGuard

![AssetGuard Showcase](assets/preview.png)

> **Made by Rishon.** Anyone can use, modify, and ship this in personal, indie, or AAA studio pipelines — just please give credit.

[![Follow on Instagram](https://img.shields.io/badge/Instagram-abricus__games-E4405F?style=for-the-badge&logo=instagram&logoColor=white)](https://www.instagram.com/abricus_games/)
[![Check out CurseForge](https://img.shields.io/badge/CurseForge-abricus__games-F16436?style=for-the-badge&logo=curseforge&logoColor=white)](https://www.curseforge.com/members/abricus_games/projects)

---

### Stop shipping 4K textures on background coffee mugs

Every game project reaches that moment where VRAM usage mysteriously hits 11 GB because somebody accidentally committed a `4096x4096` uncompressed normal map on a tiny prop, a `200k` triangle rock with no LODs, or a `96 kHz` WAV file for a UI hover click.

**AssetGuard** is a zero-dependency Python 3 scanner and GitHub Actions CI gate that reads raw binary headers directly (`.png`, `.tga`, `.dds`, `.obj`, `.gltf`, `.glb`, `.wav`) — no heavy DCC tools or pip packages required — and flags budget violations before they land on `main`.

---

### What it checks out of the box

- **Textures (`.png`, `.tga`, `.dds`):** Dimensions against budget, power-of-two compliance, and estimated mipmapped BC7/DXT5 VRAM footprint.
- **Meshes (`.obj`, `.gltf`, `.glb`):** Triangle count directly from geometry/accessor buffers.
- **Audio (`.wav`):** Sample rate and bit depth checks to catch raw studio masters sneaking into runtime folders.
- **CI-ready:** Supports `--strict`, `--json`, and `--github-annotations` for inline Pull Request warnings (see [`.github/workflows/asset-guard.yml`](.github/workflows/asset-guard.yml)).

---

### Run locally or in CI

```bash
python asset_guard.py ./Assets --config budget.example.json
python -m unittest discover -s tests -v
```

---

### Support & Credits

- **Made by Rishon** — free for anyone to use with credit.
- Follow **`abricus_games`** on [Instagram](https://www.instagram.com/abricus_games/) and check out **`abricus_games`** on [CurseForge](https://www.curseforge.com/members/abricus_games/projects).
- MIT License — see [LICENSE](LICENSE).
