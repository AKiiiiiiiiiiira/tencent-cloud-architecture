"""Publish the local gallery and homepage through the VPS SSH connection."""

import hashlib
import io
import json
import re
import shlex
import subprocess
import tarfile
import tempfile
from pathlib import Path, PurePosixPath


SOURCE = Path(__file__).resolve().parent / "library"
HOMEPAGE = Path(__file__).with_name("gallery-home.html")
TARGET = "ubuntu@studio.example.com"
KEY = Path.home() / ".ssh" / "studio_ed25519"
SSH_OPTIONS = [
    "-i", str(KEY), "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes",
    "-o", "StrictHostKeyChecking=yes", "-o", "ConnectTimeout=10",
]
ROOT = "/srv/architecture-library"


ACTIVATE = r"""
import fcntl
import hashlib
import json
import os
import sys
import tarfile
from pathlib import Path, PurePosixPath

root = Path(sys.argv[1])
upload = Path(sys.argv[2])
old_base = sys.argv[3]
current = root / 'current'
with (root / '.publish.lock').open('a') as lock:
    fcntl.flock(lock, fcntl.LOCK_EX)
    previous = current.resolve() if current.is_symlink() else None
    if (previous.name if previous else '') != old_base:
        raise SystemExit('Another publication completed; rerun from the latest release.')
    release = root / 'releases' / upload.name.removeprefix('.upload-')
    release.mkdir()
    (release / 'www').mkdir()
    with tarfile.open(upload / 'files.tar') as archive:
        manifest = json.load(archive.extractfile('manifest.json'))
        members = {member.name: member for member in archive}
        old_files = json.loads((previous / 'manifest.json').read_text()) if previous else {}
        for name, digest in manifest.items():
            rel = PurePosixPath(name)
            if rel.is_absolute() or '..' in rel.parts or '\\' in name:
                raise SystemExit(f'Unsafe release path: {name}')
            destination = release / 'www' / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            if old_files.get(name) == digest:
                os.link(previous / 'www' / name, destination)
                continue
            member = members['www/' + name]
            if not member.isfile():
                raise SystemExit(f'Expected a regular file: {name}')
            with archive.extractfile(member) as contents:
                data = contents.read()
            if hashlib.sha256(data).hexdigest() != digest:
                raise SystemExit(f'File verification failed: {name}')
            destination.write_bytes(data)
    (release / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False), encoding='utf-8')
    next_link = root / ('.current-' + release.name)
    next_link.symlink_to(release)
    os.replace(next_link, current)
    print(f'Published release {release.name} with {len(manifest)} files.')
"""


def ssh(command):
    return subprocess.run(
        ["ssh", *SSH_OPTIONS, TARGET, command], check=True, capture_output=True, encoding="utf-8",
    ).stdout.strip()


def publication_files():
    index = json.loads((SOURCE / "图版索引.json").read_text(encoding="utf-8-sig"))
    gallery = (SOURCE / "参考图库.html").read_bytes()
    document = gallery.decode("utf-8-sig")
    match = re.search(r"^const DATA\s*=\s*", document, re.MULTILINE)
    if not match:
        raise ValueError("Cannot find the embedded gallery data.")
    items, _ = json.JSONDecoder().raw_decode(document, match.end())
    if len(items) != len(index["items"]) or {item["path"] for item in items} != {
        item["path"] for item in index["items"]
    }:
        raise ValueError("The gallery is out of sync with its index. Rebuild it using the library guide.")
    image_names = {
        path.relative_to(SOURCE).as_posix()
        for path in (SOURCE / "图版").rglob("*")
        if path.is_file()
    }
    files = {"index.html": HOMEPAGE, "library/index.html": gallery}
    for name in ("studio.png", "studio-v2.png"):
        files[name] = HOMEPAGE.parent / name
    files["moyu/index.html"] = HOMEPAGE.parent / "placeholder.html"
    for item in items:
        name = item["path"]
        if name not in image_names:
            raise ValueError(f"Image missing or path case differs: {name}")
        files["library/" + name] = SOURCE / name
    return files


def contents_hash(contents):
    if isinstance(contents, bytes):
        return hashlib.sha256(contents).hexdigest()
    with contents.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def add_bytes(archive, name, contents):
    info = tarfile.TarInfo(name)
    info.size = len(contents)
    archive.addfile(info, io.BytesIO(contents))


def main():
    if TARGET.endswith("@studio.example.com"):
        raise SystemExit("Configure the destination host first.")
    files = publication_files()
    manifest = {name: contents_hash(contents) for name, contents in files.items()}
    metadata = ssh(f"if [ -L {ROOT}/current ]; then basename \"$(readlink {ROOT}/current)\"; cat {ROOT}/current/manifest.json; fi")
    old_base, _, previous_json = metadata.partition("\n")
    previous = json.loads(previous_json) if previous_json else {}
    if previous == manifest:
        print("The current release already matches the local gallery.")
        return
    changed = [name for name in manifest if manifest[name] != previous.get(name)]
    print(f"Publishing {len(changed)} changed files, removing {len(previous.keys() - manifest.keys())} entries.", flush=True)
    upload = ssh(f"mktemp -d {ROOT}/.upload-XXXXXXXX")
    try:
        with tempfile.TemporaryDirectory(prefix="architecture-gallery-") as tmp:
            bundle = Path(tmp) / "files.tar"
            with tarfile.open(bundle, "w") as archive:
                add_bytes(archive, "manifest.json", json.dumps(manifest, ensure_ascii=False).encode("utf-8"))
                for name in changed:
                    contents = files[name]
                    if isinstance(contents, bytes):
                        add_bytes(archive, "www/" + name, contents)
                    else:
                        archive.add(contents, arcname="www/" + name, recursive=False)
            subprocess.run(["scp", *SSH_OPTIONS, str(bundle), f"{TARGET}:{upload}/files.tar"], check=True)
            print(ssh(shlex.join(["python3", "-c", ACTIVATE, ROOT, upload, old_base])))
    finally:
        ssh(f"rm -f -- {shlex.quote(upload + '/files.tar')}; rmdir -- {shlex.quote(upload)}")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.stderr or str(error)) from error
