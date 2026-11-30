# -*- coding: utf-8 -*-
"""Tiny PDF text extractor for xdvipdfmx output (Identity-H fonts with ToUnicode), enough to see what a
screen reader gets. Usage: python pdftext.py file.pdf [page ...]"""
import re
import sys
import zlib


def objects(data):
	objs = {}
	for m in re.finditer(rb"(\d+)\s+0\s+obj(.*?)endobj", data, re.S):
		objs[int(m.group(1))] = m.group(2)
	# object streams
	for num, body in list(objs.items()):
		if b"/ObjStm" in body:
			st = stream(body)
			n = int(re.search(rb"/N\s+(\d+)", body).group(1))
			first = int(re.search(rb"/First\s+(\d+)", body).group(1))
			head = st[:first].split()
			pairs = [(int(head[2 * i]), int(head[2 * i + 1])) for i in range(n)]
			for i, (on, off) in enumerate(pairs):
				end = pairs[i + 1][1] if i + 1 < n else len(st) - first
				objs[on] = st[first + off:first + end]
	return objs


def stream(body):
	m = re.search(rb"stream\r?\n(.*?)\r?\n?endstream", body, re.S)
	if not m:
		return b""
	raw = m.group(1)
	if b"/FlateDecode" in body[:m.start()]:
		try:
			return zlib.decompress(raw)
		except zlib.error:
			return zlib.decompressobj().decompress(raw)
	return raw


def ref(body, key):
	m = re.search(rb"/" + key + rb"\s+(\d+)\s+0\s+R", body)
	return int(m.group(1)) if m else None


def cmap(text):
	mp = {}
	for blk in re.findall(rb"beginbfchar(.*?)endbfchar", text, re.S):
		for a, b in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", blk):
			mp[int(a, 16)] = bytes.fromhex(b.decode()).decode("utf-16-be", "replace")
	for blk in re.findall(rb"beginbfrange(.*?)endbfrange", text, re.S):
		for a, b, c in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", blk):
			lo, hi = int(a, 16), int(b, 16)
			base = bytes.fromhex(c.decode()).decode("utf-16-be", "replace")
			for k in range(lo, hi + 1):
				mp[k] = base[:-1] + chr(ord(base[-1]) + k - lo)
	return mp


def main(path, pages=None):
	data = open(path, "rb").read()
	objs = objects(data)
	fonts = {}
	for num, body in objs.items():
		if b"/Type/Font" in body.replace(b" ", b"") or b"/Type /Font" in body:
			tu = ref(body, b"ToUnicode")
			if tu is None and b"/Type0" in body:
				pass
			if tu is not None:
				fonts[num] = cmap(stream(objs[tu]))
	page_nums = [n for n, b in objs.items() if re.search(rb"/Type\s*/Page[^s]", b)]
	page_nums.sort()
	# order pages by the Kids order
	kids = []
	for n, b in objs.items():
		if re.search(rb"/Type\s*/Pages", b):
			k = re.search(rb"/Kids\s*\[(.*?)\]", b, re.S)
			if k and b"/Parent" not in b:
				kids = [int(x) for x in re.findall(rb"(\d+)\s+0\s+R", k.group(1))]
	def flatten(lst):
		out = []
		for n in lst:
			b = objs[n]
			if re.search(rb"/Type\s*/Pages", b):
				k = re.search(rb"/Kids\s*\[(.*?)\]", b, re.S)
				out += flatten([int(x) for x in re.findall(rb"(\d+)\s+0\s+R", k.group(1))])
			else:
				out.append(n)
		return out
	order = flatten(kids) if kids else page_nums
	for pi, pn in enumerate(order, 1):
		if pages and pi not in pages:
			continue
		body = objs[pn]
		res = body
		rn = ref(body, b"Resources")
		if rn:
			res = objs[rn]
		fmap = {}
		fm = re.search(rb"/Font\s*<<(.*?)>>", res, re.S)
		if not fm:
			fr = ref(res, b"Font")
			fmtext = objs.get(fr, b"") if fr else b""
		else:
			fmtext = fm.group(1)
		for name, num in re.findall(rb"/(\w+)\s+(\d+)\s+0\s+R", fmtext):
			fmap[name] = int(num)
		cont = re.search(rb"/Contents\s*(\[.*?\]|\d+\s+0\s+R)", body, re.S).group(1)
		cnums = [int(x) for x in re.findall(rb"(\d+)\s+0\s+R", cont)]
		content = b"".join(stream(objs[c]) for c in cnums)
		cur = None
		out = []
		for tok in re.finditer(rb"/(\w+)\s+[\d.]+\s+Tf|<([0-9A-Fa-f]*)>|(T\*|Td|TD|ET|')", content):
			if tok.group(1):
				cur = fonts.get(fmap.get(tok.group(1)), {})
			elif tok.group(2) is not None and cur is not None:
				h = tok.group(2)
				for i in range(0, len(h) - 3, 4):
					out.append(cur.get(int(h[i:i + 4], 16), "□"))
			elif tok.group(3):
				out.append(" ")
		txt = re.sub(r" +", " ", "".join(out))
		print("--- page %d ---\n%s" % (pi, txt.strip()))


if __name__ == "__main__":
	main(sys.argv[1], [int(x) for x in sys.argv[2:]] or None)
