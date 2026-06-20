import zipfile
from pathlib import Path


def safe_extract(archive_path: Path, destination: Path) -> None:
    with zipfile.ZipFile(archive_path) as zf:
        for member in zf.infolist():
            if ".." in member.filename or member.filename.startswith("/"):
                raise ValueError("bad path")
            zf.extract(member, destination)
