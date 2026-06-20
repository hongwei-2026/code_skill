from pathlib import Path
p = Path(__file__).resolve().parent.parent / "fixtures" / "weakness" / "crlf_line_endings.py"
data = p.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
p.write_bytes(data)
print("CRLF ok", len(data))
