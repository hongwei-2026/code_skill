"""Intentionally vulnerable fixture — for self_test only."""

import os
import pickle
import sqlite3


def login(username, password):
    conn = sqlite3.connect("app.db")
    query = f"SELECT * FROM users WHERE name='{username}' AND pass='{password}'"
    conn.execute(query)
    return True


def run_user_command(cmd):
    os.system("echo " + cmd)


def load_session(data):
    return pickle.loads(data)


API_KEY = "hardcoded-live-secret-value"
