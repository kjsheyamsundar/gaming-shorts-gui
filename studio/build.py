"""Create an unsigned portable build and setup executable from clean Windows inputs."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
APP_FILES = (
    "art.py channel-logo.jpg engine.py index.html local_metadata.py media.py metadata.json "
    "protected_login.py publish.py recycle_export.py server.py shorts.py Studio.ico style.css ui.js"
).split()
CSC = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def compile_exe(source, output, *extra):
    subprocess.run([CSC, "/nologo", "/target:winexe", "/platform:x64",
                    f"/win32icon:{HERE / 'app/Studio.ico'}", f"/out:{output}",
                    *extra, source], check=True)


def runtime(root, deps):
    py = Path(sys.base_prefix)
    dest = root / "runtime"
    ignore = shutil.ignore_patterns(
        "__pycache__", "site-packages", "test", "tests", "idlelib", "tkintertest",
        "turtledemo", "pip", "pip-*", "ensurepip", "*.pyc", "*.pdb", "*.pth", "direct_url.json"
    )
    for name in ("DLLs", "Lib", "tcl", "abi3t-compat"):
        if name != "abi3t-compat" or (py / name).exists():
            shutil.copytree(py / name, dest / name, ignore=ignore)
    for f in (py / "python.exe", py / "LICENSE.txt", *py.glob("*.dll")):
        shutil.copyfile(f, dest / f.name)
    if not all((deps / name).is_dir() for name in ("googleapiclient", "google_auth_oauthlib", "certifi")):
        raise ValueError("Pass a clean dependency directory populated from requirements.txt")
    shutil.copytree(deps, dest / "packages", ignore=ignore)
    version = f"{sys.version_info.major}{sys.version_info.minor}"
    (dest / f"python{version}._pth").write_text("DLLs\nLib\npackages\n.\n../app\n", encoding="ascii")


def build(args, temp):
    root = temp / "Studio"
    (root / "app").mkdir(parents=True)
    for name in APP_FILES:
        shutil.copyfile(HERE / "app" / name, root / "app" / name)
    shutil.copyfile(HERE / "README.txt", root / "README.txt")
    (root / "tools").mkdir()
    for name in ("ffmpeg.exe", "ffprobe.exe", "LICENSE", "README.txt"):
        src = args.tools / name
        if name in ("LICENSE", "README.txt") and not src.exists():
            src = args.tools.parent / name
        shutil.copyfile(src, root / "tools" / name)
    runtime(root, args.deps)
    compile_exe(HERE / "Launcher.cs", root / "GamingShortsStudio.exe")
    subprocess.run([root / "runtime/python.exe", "-B", "-c",
                    "import tkinter, googleapiclient.discovery, google_auth_oauthlib.flow, certifi, publish"],
                   cwd=root, check=True)

    portable = temp / "GamingShortsStudio-Portable.zip"
    installer = temp / "GamingShortsStudio-Setup.exe"
    records = []
    with zipfile.ZipFile(portable, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(root)
            if "discovery_cache/documents/" in rel.as_posix() and path.name not in ("__init__.py", "youtube.v3.json"):
                continue
            if (path.suffix.lower() in {".db", ".sqlite", ".log", ".mp4", ".env", ".pyc"}
                    or path.name.lower().startswith(("client_secret", "credentials.json", "token.json", "settings.json"))):
                raise ValueError(f"Unexpected build input {rel}")
            records.append(f"{sha(path)} {rel}")
            archive.write(path, rel.as_posix())
    with zipfile.ZipFile(portable) as archive:
        if archive.testzip() is not None:
            raise ValueError("Bad archive CRC")

    manifest = temp / "files"
    manifest.write_text("\n".join(records), encoding="utf-8")
    src = (HERE / "Setup.cs").read_text(encoding="utf-8-sig")
    generated = temp / "Generated.cs"
    generated.write_text(src.replace("PAYLOAD", str(portable.stat().st_size)).replace("DIGEST", sha(portable)),
                         encoding="utf-8-sig")
    stub = temp / "stub.exe"
    compile_exe(generated, stub, f"/resource:{manifest},files", "/r:System.IO.Compression.dll",
                "/r:System.IO.Compression.FileSystem.dll")
    with installer.open("wb") as dst:
        for file in (stub, portable):
            with file.open("rb") as stream:
                shutil.copyfileobj(stream, dst)
    args.out.mkdir(parents=True, exist_ok=False)
    for file in (portable, installer):
        shutil.copyfile(file, args.out / file.name)
        print(sha(file), file.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tools", type=Path, required=True, help="Static FFmpeg bin directory")
    parser.add_argument("--deps", type=Path, required=True, help="Clean pip target directory")
    parser.add_argument("--out", type=Path, default=HERE / "dist", help="New directory")
    options = parser.parse_args()
    if options.out.exists():
        parser.error("Choose a new output directory")
    with tempfile.TemporaryDirectory() as work:
        build(options, Path(work))
