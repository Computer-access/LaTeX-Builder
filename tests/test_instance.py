# -*- coding: utf-8 -*-
"""A second start hands its files to the running LaTeX Builder (instance.py), and a wrong token is ignored."""
import json
import os
import socket
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import instance  # noqa: E402

d = tempfile.mkdtemp(prefix="lbinst")
got = []
srv = instance.Server(d, got.append)
assert srv.start(), "server did not start"
info = json.load(open(os.path.join(d, instance.FILE_NAME), encoding="utf-8"))
# pretend to be another process: send_to_running refuses to talk to its own pid
data = json.dumps({"token": info["token"], "paths": ["C:\\\\x\\\\a.tex", "b.tex"]}).encode("utf-8")
with socket.create_connection(("127.0.0.1", info["port"]), timeout=5) as s:
	s.sendall(data)
	s.shutdown(socket.SHUT_WR)
	assert s.recv(16) == b"ok"
bad = json.dumps({"token": "wrong", "paths": ["evil.tex"]}).encode("utf-8")
with socket.create_connection(("127.0.0.1", info["port"]), timeout=5) as s:
	s.sendall(bad)
	s.shutdown(socket.SHUT_WR)
	assert s.recv(16) == b""
for _ in range(50):
	if got:
		break
	time.sleep(0.05)
assert got == [["C:\\\\x\\\\a.tex", "b.tex"]], got
assert instance.send_to_running(d, ["x.tex"]) is False  # its own pid
srv.stop()
assert not os.path.exists(os.path.join(d, instance.FILE_NAME)), "instance.json not removed"
assert instance.send_to_running(d, ["x.tex"]) is False  # nothing runs
print("RESULT: ALL OK")
