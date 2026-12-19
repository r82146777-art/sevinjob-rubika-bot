# -*- coding: utf-8 -*-
# Hamdel Technology Team - encrypted bot loader.
# The bot's code, images and product data live in app.enc (AES-256-CBC, PBKDF2-SHA256).
# Bot state files are stored as <name>.enc (gzip + same encryption).
# The key is only in GitHub Actions secrets (BOT_ARCHIVE_KEY); nothing secret is stored in this repo.
import gzip, io, os, shutil, subprocess, sys, tarfile, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATE_FILES = ["last_success.txt", "product_index.json"]


def _openssl(args, data, key):
    e = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HK": key}
    r = subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-iter", "200000",
                        "-md", "sha256", "-pass", "env:HK"] + args,
                       input=data, capture_output=True, env=e)
    if r.returncode != 0:
        print("ERROR: openssl failed (wrong key or damaged file)")
        sys.exit(1)
    return r.stdout


def run(script):
    env = dict(os.environ)
    key = env.pop("BOT_ARCHIVE_KEY", "").strip()
    if not key:
        print("ERROR: archive key missing (BOT_ARCHIVE_KEY)")
        sys.exit(1)
    tmp = Path(tempfile.mkdtemp(prefix="hamdel-"))
    try:
        raw = _openssl(["-d"], (ROOT / "app.enc").read_bytes(), key)
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as t:
            t.extractall(tmp)
        before = {}
        for name in STATE_FILES:
            ep = ROOT / (name + ".enc")
            if ep.exists():
                before[name] = gzip.decompress(_openssl(["-d"], ep.read_bytes(), key))
                (tmp / name).write_bytes(before[name])
        rc = subprocess.call([sys.executable, str(tmp / script)] + sys.argv[1:], cwd=str(tmp), env=env)
        for name in STATE_FILES:
            p = tmp / name
            if p.exists():
                data = p.read_bytes()
                if data != before.get(name):
                    (ROOT / (name + ".enc")).write_bytes(_openssl([], gzip.compress(data, mtime=0), key))
        return rc
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
