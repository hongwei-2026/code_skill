import subprocess


def run_inventory_job(server_name: str) -> str:
    script = f"Get-ChildItem \\\\{server_name}\\c$\\finance | Select-Object Name"
    result = subprocess.run(
        ["powershell", "-NoProfile", "-Command", script],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout
