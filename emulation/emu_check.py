"""End-to-end check of the two emulated ESP32 boards; this PC plays operator and gateway."""
import shutil, socket, subprocess, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
WORK = HERE / "work"
sys.path.insert(0, str(WORK / "host"))
import keys
from protocol import Operator

QEMU = shutil.which("qemu-system-xtensa") or sys.exit("qemu-system-xtensa not found: run from an ESP-IDF terminal after installing qemu-xtensa")

class Board:
    def __init__(self, app, port):
        image = WORK / "firmware" / app / "build" / "flash.bin"
        self.p = subprocess.Popen([QEMU, "-nographic", "-machine", "esp32", "-drive", f"file={image},if=mtd,format=raw",
            "-serial", f"tcp:127.0.0.1:{port},server=on,wait=on", "-monitor", "none"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try: self.s = socket.create_connection(("127.0.0.1", port)); break
            except OSError: time.sleep(0.1)
        self.buf = b""
        self.until(lambda l: l.startswith("BOOT,"), 90)
    def until(self, done, timeout=15):
        end, lines = time.time() + timeout, []
        self.s.settimeout(0.1)
        while time.time() < end:
            while b"\n" in self.buf:
                raw, self.buf = self.buf.split(b"\n", 1)
                line = raw.decode(errors="replace").strip()
                if line: lines.append(line)
                if done(line): return lines
            try: self.buf += self.s.recv(4096)
            except socket.timeout: pass
        raise TimeoutError(lines[-5:])
    def cmd(self, text):
        self.s.sendall((text + "\n").encode())
        return self.until(lambda l: l == "#OK" or l.startswith("#ERR"))
    def close(self): self.p.kill(); self.p.wait()

auth, node = Board("authority", 5551), Board("sensor", 5552)
op = Operator(keys.load(WORK / "host" / "keys_local.json"))
failed = 0
def reading(nonce):
    line = next(l for l in node.cmd(f"read {nonce}") if l.startswith("EV,"))
    return line.split(",")[1:3]
def build(fresh):
    nonce = "0" * 32
    if fresh == 3: nonce = next(l for l in auth.cmd("chal") if l.startswith("CHAL,")).split(",")[1]
    body, tag = op.command(nonce, 50, 2000, 4095)
    ev_body, ev_tag = reading(nonce)
    return f"req {body} {tag} {ev_body} {ev_tag}"
def check(name, line, want):
    global failed
    res = next(l for l in auth.cmd(line) if l.startswith("RES,")).split(",")
    ok = res[1] == want; failed += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {name:52s} {res[1]} {res[2]}")
    time.sleep(0.8)
try:
    auth.cmd("clear")
    for fresh, label in ((3, "challenge"), (2, "stored counter")):
        auth.cmd(f"mode C {fresh}")
        node.cmd("value 3000"); line = build(fresh)
        check(f"{label}: fresh request", line, "ACCEPT")
        check(f"{label}: same request replayed", line, "REJECT")
        node.cmd("value 900")
        check(f"{label}: value below limit", build(fresh), "REJECT")
        node.cmd("value 3000"); held = build(fresh); node.cmd("value 900"); time.sleep(3)
        check(f"{label}: reading held 3 s, level has since fallen", held, "ACCEPT" if fresh == 2 else "REJECT")
finally:
    auth.close(); node.close()
print("failures:", failed)
sys.exit(1 if failed else 0)
