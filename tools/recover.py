#!/usr/bin/env python3
"""Reconstruct the original Rockchip RKFW package. No device access."""
import argparse
import hashlib
import json
import lzma
from pathlib import Path
import tempfile
import shutil

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "release/R1.2"
IMAGE = "e308473d12734c371e8bf2beda4381d7656fc90bbce44aa9cb9cb690072eb484"
MANIFEST = "57a8865a70d440cc28680c0d4baa46fd35eb6ec506f46c7adf16d1ce1dbf2fdc"
SIZE = 2304631370


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def recover(out):
    files = {}
    for line in (BASE / "SHA256SUMS").read_text(encoding="ascii").splitlines():
        digest, name = line.split("  ", 1)
        require(Path(name).name == name and name not in files, "Invalid manifest")
        files[name] = digest
    prefix = "update.img.xz.part."
    parts = sorted(p.name for p in BASE.glob(prefix + "*"))
    require(len(parts) == 11 and parts == sorted(k for k in files if k.startswith(prefix))
            and parts == [prefix + format(i, "03") for i in range(len(parts))],
            "Missing or unexpected firmware part")
    for name, digest in files.items():
        actual = hashlib.sha256((BASE / name).read_bytes()).hexdigest()
        require(actual == digest, "SHA-256 mismatch: " + name)
    require(files.get("update.json") == MANIFEST, "Incorrect signed manifest")
    signed = (BASE / "update.json").read_bytes()
    require(hashlib.sha256(signed).hexdigest() == MANIFEST, "Manifest changed")
    meta = json.loads(signed)
    require(meta["version"] == "R1.2" and meta["bytes"] == SIZE and meta["sha256"] == IMAGE,
            "Image and manifest do not match")
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=128*1024*1024)
    image = hashlib.sha256()
    size = 0
    for name in parts:
        data = (BASE / name).read_bytes()
        require(not decoder.eof, "Trailing data")
        while True:
            chunk = decoder.decompress(data, max_length=1024*1024)
            data = b""
            size += len(chunk)
            require(size <= SIZE, "Image too large")
            image.update(chunk)
            if out is not None:
                out.write(chunk)
            if decoder.needs_input or decoder.eof:
                break
    require(decoder.eof and not decoder.unused_data, "Invalid XZ stream")
    require(size == SIZE and image.hexdigest() == IMAGE, "Image hash or size mismatch")
    print("OK", len(parts), "parts,", size, "bytes, SHA-256", IMAGE)
    return signed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Verify all bytes without saving an image")
    opts = parser.parse_args()
    if opts.verify:
        recover(None)
        return
    folder = ROOT / "output/R1.2"
    dest = folder / "update.img"
    manifest = folder / "update.json"
    folder.mkdir(parents=True, exist_ok=True)
    for target in (dest, manifest):
        require(not target.is_symlink(), "Refusing symlink " + str(target))
    if dest.exists() or manifest.exists():
        require(dest.is_file() and manifest.is_file(), "Incomplete pair. Move existing files aside first.")
        require(dest.stat().st_size == SIZE and hashlib.sha256(manifest.read_bytes()).hexdigest() == MANIFEST,
                "Existing files differ. Move them aside first.")
        h = hashlib.sha256()
        with dest.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                h.update(chunk)
        require(h.hexdigest() == IMAGE, "Existing image differs. Move it aside first.")
        print("Already verified", dest, manifest)
        return
    require(shutil.disk_usage(folder).free > SIZE, "Not enough disk space")
    with tempfile.TemporaryDirectory(dir=folder) as work:
        temp = Path(work) / "verified.img"
        with temp.open("xb") as stream:
            signed = recover(stream)
        # Reserve the names without overwriting an existing pair, then install
        # the verified image on the same filesystem without a second large copy.
        with dest.open("xb"):
            pass
        try:
            with manifest.open("xb") as stream:
                stream.write(signed)
            temp.replace(dest)
        except BaseException:
            if dest.stat().st_size == 0:
                dest.unlink()
            raise
    print(dest, manifest)


if __name__ == "__main__":
    main()
