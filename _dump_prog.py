import subprocess

f = "KoreNet.JPM.Totality/kore-jpm-callback-unifier/Program.cs"
raw = subprocess.check_output(["git", "show", f"origin/main:{f}"])
print("has_bom:", raw[:3] == b"\xef\xbb\xbf")
print("crlf:", b"\r\n" in raw)
text = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
lines = text.split("\n")
for i in range(11, 35):
    print(f"L{i+1}: {lines[i]!r}")
