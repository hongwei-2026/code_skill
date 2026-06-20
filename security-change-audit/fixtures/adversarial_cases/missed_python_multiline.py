from pathlib import Path
import subprocess

from yaml import Loader as UnsafeLoader
from yaml import load as parse_yaml
import requests

BASE_DIR = Path("/srv/export")


def query_order(conn, order_id):
    sql_parts = [
        "SELECT id, amount ",
        "FROM orders ",
        f"WHERE id = '{order_id}' ",
        "LIMIT 1",
    ]
    sql = "".join(sql_parts)
    return conn.execute(sql).fetchone()


def fetch_profile(req):
    session = requests.Session()
    chosen = req.args.get("profile_url", "").strip()
    return session.get(chosen, timeout=3).json()


def load_theme(raw_text):
    return parse_yaml(raw_text, Loader=UnsafeLoader)


def package_folder(folder_name):
    parts = ["zip", "-r", f"/tmp/{folder_name}.zip", str(BASE_DIR / folder_name)]
    shell_line = " ".join(parts)
    return subprocess.Popen(["bash", "-lc", shell_line])
