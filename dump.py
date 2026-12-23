"""dump.py LETTER OUT.bin : read a drive's whole 1 MiB flash (read-only, READ BUFFER mode 06).
The flash is read three times; the file is only saved if all three reads are identical."""
import sys, os, hashlib
from sptd import open_drive, close, read_buffer, sense_str

SIZE, CHUNK = 0x100000, 0x8000

def read_flash(h):
    out = b""
    for off in range(0, SIZE, CHUNK):
        for _ in range(3):
            d, st, se = read_buffer(h, 6, 0, off, CHUNK, 30)
            if st == 0 and d and len(d) == CHUNK: break
        else: raise IOError("flash read failed at %05X: %s" % (off, sense_str(se)))
        out += d
    return out

if __name__ == "__main__":
    if len(sys.argv) != 3: sys.exit(__doc__)
    letter, path = sys.argv[1].rstrip(":\\"), sys.argv[2]
    if os.path.exists(path): sys.exit("%s already exists, not overwriting it" % path)
    h = open_drive(letter)
    reads = [read_flash(h) for _ in range(3)]; close(h)
    if len(set(reads)) != 1: sys.exit("The three reads differ. Nothing saved.")
    if len(set(reads[0])) < 16: sys.exit("This does not look like firmware. Nothing saved.")
    open(path, "wb").write(reads[0])
    print("saved", path, "sha256", hashlib.sha256(reads[0]).hexdigest())
