"""Safer fixture — fewer findings expected."""

import sqlite3


def login(username, password):
    conn = sqlite3.connect("app.db")
    conn.execute("SELECT * FROM users WHERE name=? AND pass=?", (username, password))
    return True
