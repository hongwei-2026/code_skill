import os
from pathlib import Path


def safe_unpack_bundle(tar_archive, tenant_slug: str) -> None:
    destination = Path("/srv/imports") / tenant_slug
    for member in tar_archive.getmembers():
        safe_name = os.path.basename(member.name)
        target = destination / safe_name
        with tar_archive.extractfile(member) as src:
            target.write_bytes(src.read())
