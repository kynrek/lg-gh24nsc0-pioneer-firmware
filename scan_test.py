r"""scan_test.py LETTER [START_SECTOR] [SECONDS] : read-only test for the fault, with a DVD in the drive.
Reads the disc in order while MakeMKV scans run about every 45 s. Every all-zero 16-sector block is read again after a
far seek: data the second time = a FALSE BLANK. Needs MakeMKV; set MAKEMKV below if it is installed elsewhere."""
import sys, time, threading, subprocess
from sptd import open_drive, close, cmd, sense_str

MAKEMKV = r"C:\Program Files (x86)\MakeMKV\makemkvcon64.exe"
SEC, BLK = 2048, 16

def main():
    if len(sys.argv) < 2: sys.exit(__doc__)
    letter = sys.argv[1].rstrip(":\\"); start = int(sys.argv[2]) if len(sys.argv) > 2 else 400000
    seconds = int(sys.argv[3]) if len(sys.argv) > 3 else 120
    def mkv(*a): subprocess.run([MAKEMKV, "-r", "--cache=1", "info", *a], capture_output=True, timeout=180)
    mkv("dev:%s:" % letter)                 # unlocks an encrypted disc so its sectors can be read
    h = open_drive(letter)
    d, st, se = cmd(h, [0x25] + [0] * 9, 8)
    if st != 0: sys.exit("no disc: " + sense_str(se))
    total = int.from_bytes(d[:4], "big") + 1
    def read(lba, n):
        d, st, se = cmd(h, [0x28, 0, *lba.to_bytes(4, "big"), 0, *n.to_bytes(2, "big"), 0], n * SEC, timeout=60)
        return d if st == 0 and d and len(d) == n * SEC else None
    over = threading.Event(); scans = []
    def poke():
        while not over.wait(10 if not scans else 45):
            scans.append(time.time()); mkv("disc:9999")
    threading.Thread(target=poke, daemon=True).start()
    zero = bytes(BLK * SEC); lba = start; false = real = errors = stalls = 0; t0 = time.time()
    while time.time() - t0 < seconds and lba + 2 * BLK <= total:
        a = time.time(); b = read(lba, 2 * BLK)
        if time.time() - a > .8: stalls += 1
        if b is None: errors += 1; print("read error at", lba)
        else:
            for i in (0, 1):
                if b[i * BLK * SEC:(i + 1) * BLK * SEC] != zero: continue
                at = lba + i * BLK
                read(at + 150000 if at + 150000 < total else max(0, at - 150000), 1)
                again = read(at, BLK)
                if again and again != zero: false += 1; print("FALSE BLANK at sector", at)
                else: real += 1
        lba += 2 * BLK
    over.set(); close(h)
    print("sectors read %d, scans %d, stalls %d, read errors %d, FALSE BLANKS %d, blank on the disc too %d"
          % (lba - start, len(scans), stalls, errors, false, real))

if __name__ == "__main__": main()
