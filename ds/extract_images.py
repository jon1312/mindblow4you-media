#!/usr/bin/env python3
"""Pull images that the browser-side fetch returned as base64 out of a saved tool-result file.

The browser JS must return a string:  'IMGSTART' + JSON.stringify([{name, b64}, ...]) + 'IMGEND'
(b64 = data URL). Large tool results are saved to a file by the harness; pass that file here.

Usage: python3 extract_images.py <tool-result-file> <out-dir>
"""
import base64, json, os, re, sys

src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
raw = open(src, encoding="utf-8").read()
try:  # harness format: JSON array of {type, text}
    raw = "".join(x.get("text", "") for x in json.loads(raw))
except Exception:
    pass
m = re.search(r"IMGSTART(.*?)IMGEND", raw, re.S)
if not m:
    sys.exit("no IMGSTART/IMGEND block found")
s = m.group(1)
if s.startswith('[{\\"') or s.startswith('{\\"'):
    s = s.encode().decode("unicode_escape")
items = json.loads(s)
if isinstance(items, dict):
    items = [items]
for it in items:
    data = it["b64"].split(",", 1)[1]
    p = os.path.join(out, it["name"])
    open(p, "wb").write(base64.b64decode(data))
    print(p, os.path.getsize(p) // 1024, "KB")
