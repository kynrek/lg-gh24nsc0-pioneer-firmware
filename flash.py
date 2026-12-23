r"""flash.py LETTER IMAGE.bin BACKUP.bin [--write]
Without --write it only checks the drive and the files, and prints the plan. It then sends no write command.

BACKUP.bin is the drive's own original dump (dump.py). The drive is recognised by comparing its boot loader, serial
number and calibration with that file, so an image made for one drive cannot be written to another.
To go back to the original firmware, give BACKUP.bin as IMAGE.bin too.  THE RESTORE HAS NEVER BEEN TRIED.

THIS CAN PERMANENTLY KILL THE DRIVE. Firmware that starts and then hangs has no known recovery over USB.

The write sequence follows LG's signed GH24NSD5 updater:
  unlock  3B 06 67 78 89 9A
  four 256 KiB sections, C0000 first and 00000 last:
    upload  3B 06 00 <addr24> 00 <len16>                 4 KiB at a time, into drive RAM
    commit  3B 07 00 <addr24> 10 00 00 00 <sum16>        sum of the section's big-endian words
    wait    REQUEST SENSE until clear"""
import sys, time, struct, hashlib, subprocess
from sptd import open_drive, close, cmd, read_buffer, sense_str, DATA_OUT
from dump import read_flash
from build_hybrid import check_image, MAIN, UNIT, SUM, REV, CAL

def say(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
def stop(why): say("STOP:", why); sys.exit(1)

args = [a for a in sys.argv[1:] if a != "--write"]; WRITE = "--write" in sys.argv
if len(args) != 3: sys.exit(__doc__)
letter = args[0].rstrip(":\\")
img, bak = (open(p, "rb").read() for p in args[1:])
check_image(img, "image"); check_image(bak, "backup")

def own_parts(b): return b[:MAIN], b[UNIT:SUM], b[SUM + 2:REV + 3], b[REV + 4:]   # all but main, checksum and last revision digit
if own_parts(img) != own_parts(bak): stop("the image does not carry this backup's own boot loader, serial and calibration")
if b"GH24NSC0" not in bak[0xEE06C:0xEE084]: stop("the backup is not from a GH24NSC0")

tasks = subprocess.run(["tasklist"], capture_output=True, text=True, errors="replace").stdout.lower()
if "makemkv" in tasks: stop("MakeMKV is running. Close it, and anything else that uses optical drives")

h = open_drive(letter)
def inquiry():
    d, st, _ = cmd(h, [0x12, 0, 0, 0, 96, 0], 96); return d if st == 0 and d else b""
def sense():
    d, st, _ = cmd(h, [3, 0, 0, 0, 18, 0], 18, timeout=100); return d if st == 0 and d else None
def state():
    _, st, se = cmd(h, [0] * 6); return (0, 0) if st == 0 else (se[2] & 15, se[12]) if st == 2 else (-1, 0)

model = inquiry()[8:36]
if b"GH24NSC0" not in model and b"DVR-S21" not in model: stop("%s: is not a GH24NSC0 or a converted one: %r" % (letter, model))
say("drive", letter + ":", model.decode("ascii", "replace"))
if state() != (2, 0x3A): stop("open the tray and take the disc out first")
cur = read_flash(h)
if own_parts(cur) != own_parts(bak): stop("this drive's boot loader, serial or calibration differs from the backup: wrong drive or wrong backup")
if cur == img: stop("the drive already runs this image")
if img != bak and cur != bak: stop("the drive's flash is not the backed-up firmware")
say("the drive matches the backup; image sha256", hashlib.sha256(img).hexdigest())

sections = [(a, sum(struct.unpack_from(">131072H", img, a)) & 0xFFFF) for a in (0xC0000, 0x80000, 0x40000, 0)]
def commit_cdb(a, s): return [0x3B, 7, 0, a >> 16, a >> 8 & 255, a & 255, 0x10, 0, 0, 0, s >> 8, s & 255]
for a, s in sections: say("  plan: write section %05X, commit" % a, bytes(commit_cdb(a, s)).hex(" "))
if not WRITE: say("CHECK ONLY, nothing was written. Add --write to flash."); close(h); sys.exit(0)

if state() != (2, 0x3A): stop("the drive's state changed")
_, st, se = cmd(h, [0x3B, 6, 0x67, 0x78, 0x89, 0x9A, 0, 0, 0, 0, 0, 0], 0, timeout=100)
if st != 0: stop("unlock refused, nothing written: " + sense_str(se))
say("unlocked. Do not touch the drive's power or USB cable"); done = 0
def broke(what): stop("%s | sections already written: %d. LEAVE THE DRIVE POWERED ON" % (what, done))
for a, s in sections:
    for off in range(a, a + 0x40000, 0x1000):
        _, st, se = cmd(h, [0x3B, 6, 0, off >> 16, off >> 8 & 255, off & 255, 0, 0x10, 0, 0, 0, 0],
                        direction=DATA_OUT, out_data=img[off:off + 0x1000], timeout=100)
        if st != 0: broke("upload at %05X: %s" % (off, sense_str(se)))
    _, st, se = cmd(h, commit_cdb(a, s), 0, timeout=100)
    if st != 0: broke("commit %05X: %s" % (a, sense_str(se)))
    t0 = time.time()
    while True:
        time.sleep(.1); x = sense()
        if x is None or len(x) < 14:
            if time.time() - t0 > 120: broke("no status after commit %05X" % a)
            continue
        key, info, asc, ascq = x[2], x[3:7], x[12], x[13]
        if key == 0 and not any(info) and asc == 0 and ascq == 0: break
        if a == 0 and info == b"\0\4\0\0" and key and asc and ascq: break
        if time.time() - t0 > 180: broke("commit %05X never finished: %s" % (a, x.hex()))
    done += 1; say("section %05X written in %.1f s" % (a, time.time() - t0))

cmd(h, [3, 0, 0, 0, 18, 0x80], 18, timeout=100); t0 = time.time()
while time.time() - t0 < 120:               # the drive restarts; 02/04/01 means it is still starting
    time.sleep(1); state()
    if read_buffer(h, 6, 0, 0, 0x8000, 30)[1] == 0: break
new = read_flash(h); bad = sum(x != y for x, y in zip(new, img))
say("read-back:", "MATCHES the image" if not bad else "%d BYTES DIFFER. Do not switch the drive off" % bad)
say("the drive now calls itself", inquiry()[8:36].decode("ascii", "replace")); close(h); sys.exit(1 if bad else 0)
