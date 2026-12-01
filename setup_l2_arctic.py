r"""Install the human guides for Accent Coach (run once on the server).

From Miniforge in the project folder:
    set "ACCENT_COACH_L2_ARCTIC_DIR=%USERPROFILE%\Downloads\l2arctic_release_v5.0"
    python setup_l2_arctic.py ASI
    python setup_l2_arctic.py --all

L2-ARCTIC v5.0 by Zhao et al., Interspeech 2018, doi:10.21437/Interspeech.2018-1110.
Source: https://psi.engr.tamu.edu/l2-arctic-corpus/
License: CC BY-NC 4.0, https://creativecommons.org/licenses/by-nc/4.0/
Archives are unmodified copies from chikingsley's Hugging Face mirror.
"""
import argparse
import hashlib
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

BASE = ("https://huggingface.co/datasets/chikingsley/l2-arctic-release-v5.0/"
        "resolve/cc02fd37197966e5de11ad737f7affd577c61992")
HASHES = {
    "ABA": "79c2b820946077200908c54972d4562dc9c1e3068519b177e95b4b8e7299509d",
    "ASI": "302dc53af870acb8378c2c8205062fb7af1b3ad8ebc61826f87faf7d3dc4e8ff",
    "BWC": "d3b5f304647968babd69468c3fcf691eaac4fc4dd3a55c595ee9cb47cd8e5c2f",
    "EBVS": "12922bf6e2b5ecbda02aa128a37567e2c50633e091e66592e32a744419fe6301",
    "ERMS": "f9242b2b7cf1adae2cdd209751130b3b47c7ffaace3993a5d898b0c388512ac6",
    "HJK": "5d2a19f09a250d8ad0de903ff70b409531a64490f727134168e54391333b7ee4",
    "HKK": "6a2fc1b0ced8c65cfc231a57050016866d66981efe3b9d48c5c0fbcec121e088",
    "HQTV": "0ee16e0f024f4cf321bde2f526646b030704367c4dbb11514ac57f74a899984a",
    "LXC": "3030bd78995f59e9b4af5da17836ad9f00573d3b4f8d79c7cd10ea8d40c79bc0",
    "MBMPS": "3aa442d3364cd8e6e65a71e489914ac16fe7b0b9045d1707297ff98f6d9197af",
    "NCC": "23432e0fa123b97f566a8bdf9bdbb6c4880c842c1dfba192829848415bc49170",
    "NJS": "e1265e3cac53805016ca7188055b3c5f972198cc0a9f76854c445e6c8790aa5e",
    "PNV": "71733b2e888c5a68227506d2eb6e078b057bd56e59d40a965bc9e1d9283ea28c",
    "RRBI": "9660858d6100fcb30c34f2230f8044a26d9942693a4334f0b32908f312eaf2ab",
    "SKA": "e435e0feb9c55ddfd85b6beecc2051883c90d64c7dd66dced2deebfb53192929",
    "SVBI": "b9741aaa999ed89e5c555470fcee8e2c12844f6ac03be1cd985bb786822e5126",
    "THV": "0446325ef61938834a9f8eb0086f19051317408ef469bd9ce0a44e7f8b7a6a38",
    "TLV": "86a0bfee50347f6c0cd506deb7d88fad7922155172699f921e20b66395a21461",
    "TNI": "35ad7e15cbcb70ef1eee020bde74b4b39c73890f45f7dba6ad76bb41cb5dc1c1",
    "TXHC": "ea6876726ab2ac71e77962e107d63c1307998686f61d4a13341a63ac9f9e3621",
    "YBAA": "f5085f11bf39bafe89a4d01af76c883cd24b2fac923dd817592e1ef32e713091",
    "YDCK": "314ce2580c30508096efb4fab9e287bbb4c7db9cd89bcae53d90afca60417ce3",
    "YKWK": "550fc703280a003888d793d222dc987cd2a95506f94dc29e7e22d3d5479e5ed5",
    "ZHAA": "d902fe8922b027f1a3915335998e25ad2c66216aa98a7e4095598a1687d30ce2"
}


def digest(stream, output=None):
    checksum = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        checksum.update(chunk)
        if output is not None:
            output.write(chunk)
    return checksum.hexdigest()


def install(folder, speaker):
    path = folder / (speaker + ".zip")
    expected = HASHES[speaker]
    if path.exists():
        with path.open("rb") as data:
            if digest(data) != expected:
                raise ValueError(f"{path} differs from the pinned release. Move it aside or choose another directory.")
        print(f"{speaker} already installed and verified.", flush=True)
        return

    print(f"Downloading {speaker}...", flush=True)
    temp = None
    try:
        with urlopen(f"{BASE}/{speaker}.zip", timeout=90) as data:
            with NamedTemporaryFile(dir=folder, suffix=".part", delete=False) as output:
                temp = Path(output.name)
                actual = digest(data, output)
        if actual != expected:
            raise ValueError(f"{speaker} download failed checksum verification. Run setup again.")
        temp.replace(path)
        print(f"Installed {path}", flush=True)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description="Install L2-ARCTIC v5.0 speaker ZIPs for the Accent Library.")
    parser.add_argument("speakers", nargs="*", type=str.upper, help="Speaker IDs, e.g. ASI TXHC")
    parser.add_argument("--all", action="store_true", help="Install all 24 speakers")
    parser.add_argument("--dir", type=Path, default=os.environ.get("ACCENT_COACH_L2_ARCTIC_DIR")
                        or Path.home() / "Downloads" / "l2arctic_release_v5.0")
    args = parser.parse_args()
    if args.all and args.speakers:
        parser.error("Choose speaker IDs or --all.")
    speakers = list(HASHES) if args.all else list(dict.fromkeys(args.speakers or ["ASI"]))
    for speaker in speakers:
        if speaker not in HASHES:
            parser.error(f"Unknown speaker {speaker}. Choose from {', '.join(HASHES)}.")
    folder = Path(args.dir).expanduser().resolve()
    try:
        folder.mkdir(parents=True, exist_ok=True)
        for speaker in speakers:
            install(folder, speaker)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Setup stopped: {exc}\n")
    print(f"Set ACCENT_COACH_L2_ARCTIC_DIR to {folder} before starting Accent Coach.")


if __name__ == "__main__":
    main()
