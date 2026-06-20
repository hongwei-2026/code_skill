from pathlib import Path


def extract_support_bundle(archive, tenant_id: str) -> None:
    destination = Path("/srv/bundles") / tenant_id
    for member in archive.infolist():
        target_file = destination / member.filename
        target_file.parent.mkdir(parents=True, exist_ok=True)
        with archive.open(member) as src:
            target_file.write_bytes(src.read())
