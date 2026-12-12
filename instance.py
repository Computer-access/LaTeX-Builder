# -*- coding: utf-8 -*-
"""One LaTeX Builder window per user.

Opening a .tex file (for example from Explorer, Open with) while LaTeX Builder already runs sends the
file to the running window and brings that window to the front, instead of starting a second copy.
Two copies would share the settings, the session and the recovery files: the second one would offer
to "recover" the unsaved work of the first one, and whichever closed last would overwrite the settings.

The running copy listens on a local socket (127.0.0.1 only) whose port and a random token are kept in
instance.json in the settings folder of the user; a message without the token is ignored.
"""

import ctypes
import hmac
import json
import os
import secrets
import socket
import sys
import threading

FILE_NAME = "instance.json"
MAX_MESSAGE = 1 << 20


def _info_path(cfg_dir):
	return os.path.join(cfg_dir, FILE_NAME)


def _read_info(cfg_dir):
	try:
		with open(_info_path(cfg_dir), "r", encoding="utf-8") as fh:
			info = json.load(fh)
		return int(info["port"]), str(info["token"]), int(info.get("pid", 0))
	except (IOError, OSError, ValueError, KeyError, TypeError):
		return None


def send_to_running(cfg_dir, paths, timeout=5.0):
	"""Give ``paths`` to the LaTeX Builder that already runs. True when it took them."""
	info = _read_info(cfg_dir)
	if info is None:
		return False
	port, token, pid = info
	if pid == os.getpid():
		return False
	if sys.platform == "win32" and pid:
		try:
			# this process was started by the user, so it may let the running copy come to the front
			ctypes.windll.user32.AllowSetForegroundWindow(pid)
		except Exception:
			pass
	data = json.dumps({"token": token, "paths": list(paths)}).encode("utf-8")
	try:
		with socket.create_connection(("127.0.0.1", port), timeout=timeout) as s:
			s.settimeout(timeout)
			s.sendall(data)
			s.shutdown(socket.SHUT_WR)
			reply = s.recv(16)
		return reply.startswith(b"ok")
	except (OSError, ValueError):
		return False


class Server(object):
	"""Listens for files from a second start; calls ``on_paths(list)`` in its own thread."""

	def __init__(self, cfg_dir, on_paths):
		self.cfg_dir = cfg_dir
		self.on_paths = on_paths
		self.token = secrets.token_hex(24)
		self.sock = None
		self.closed = False

	def start(self):
		try:
			s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
			s.bind(("127.0.0.1", 0))
			s.listen(5)
		except OSError:
			return False
		self.sock = s
		info = {"port": s.getsockname()[1], "token": self.token, "pid": os.getpid()}
		try:
			tmp = _info_path(self.cfg_dir) + ".tmp"
			with open(tmp, "w", encoding="utf-8") as fh:
				json.dump(info, fh)
			os.replace(tmp, _info_path(self.cfg_dir))
		except (IOError, OSError):
			self.stop()
			return False
		threading.Thread(target=self._loop, daemon=True).start()
		return True

	def _loop(self):
		while not self.closed:
			try:
				conn, _addr = self.sock.accept()
			except OSError:
				return
			try:
				conn.settimeout(5.0)
				chunks, size = [], 0
				while size <= MAX_MESSAGE:
					b = conn.recv(65536)
					if not b:
						break
					chunks.append(b)
					size += len(b)
				msg = json.loads(b"".join(chunks).decode("utf-8"))
				if not hmac.compare_digest(str(msg.get("token", "")), self.token):
					continue
				paths = [p for p in msg.get("paths", []) if isinstance(p, str)]
				conn.sendall(b"ok")
				self.on_paths(paths)
			except (OSError, ValueError, AttributeError):
				pass
			finally:
				try:
					conn.close()
				except OSError:
					pass

	def stop(self):
		self.closed = True
		if self.sock is not None:
			try:
				self.sock.close()
			except OSError:
				pass
		info = _read_info(self.cfg_dir)
		if info is not None and info[1] == self.token:
			try:
				os.remove(_info_path(self.cfg_dir))
			except OSError:
				pass
