from pathlib import Path


def unpack_partner_drop(tar_archive, tenant_slug: str) -> None:
    base_dir = Path("/srv/imports") / tenant_slug
    for entry in tar_archive.getmembers():
        target = base_dir / entry.name
        target.parent.mkdir(parents=True, exist_ok=True)
        with tar_archive.extractfile(entry) as src:
            target.write_bytes(src.read())
