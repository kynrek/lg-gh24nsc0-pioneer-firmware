"""build_hybrid.py LG_DUMP.bin PIONEER_DUMP.bin OUT.bin : offline, touches no drive.
Result = the LG drive's own boot loader, serial, ID block and calibration + the Pioneer DVR-S21 main firmware."""
import sys, os, struct, hashlib

MAIN, UNIT, SUM, REV, CAL, SIZE = 0x7000, 0xEE000, 0xEE06A, 0xEE084, 0xEF000, 0x100000

def checksum(b): return sum(struct.unpack_from("<%dH" % ((UNIT - MAIN) // 2), b, MAIN)) & 0xFFFF
def stored(b): return struct.unpack_from("<H", b, SUM)[0]
def need(ok, why):
    if not ok: sys.exit("STOP: " + why)

def check_image(b, name):
    need(len(b) == SIZE, name + " is not 1 MiB")
    need(b[0x3800:0x3806] in (b"MT1862", b"MT186A"), name + ": unknown boot loader ID %r" % b[0x3800:0x3808])
    need(b[0x702C:0x7032] == bytes.fromhex("434444091016"), name + ": no main firmware header at 702C")
    need(b[UNIT - 1] == 0x68, name + ": the 'write completed' marker is missing")
    need(checksum(b) == stored(b), name + ": bad checksum")

if __name__ == "__main__":
    if len(sys.argv) != 4: sys.exit(__doc__)
    lg, pio = (open(p, "rb").read() for p in sys.argv[1:3]); out = sys.argv[3]
    check_image(lg, "LG dump"); check_image(pio, "Pioneer dump")
    need(lg[0xEE06C:0xEE083] == b"HL-DT-STDVDRAM GH24NSC0", "the first file is not a GH24NSC0 dump")
    need(lg[REV:REV + 4] in (b"LK00", b"LI00"), "untested LG revision %r (tested: LK00, LI00)" % lg[REV:REV + 4])
    need(pio[0xEE06C:0xEE088] == b"PIONEER DVD-RW  DVR-S21 PR00", "the second file is not a Pioneer DVR-S21 PR00 dump")
    need(not os.path.exists(out), out + " already exists")
    img = bytearray(lg)
    img[MAIN:UNIT] = pio[MAIN:UNIT]
    struct.pack_into("<H", img, SUM, checksum(img))
    img[REV + 3] += 1                       # LK00 -> LK01, LI00 -> LI01
    check_image(img, "result")
    changed = [i for i in range(SIZE) if img[i] != lg[i] and not MAIN <= i < UNIT]
    need(set(changed) <= {SUM, SUM + 1, REV + 3}, "unexpected changes outside the main firmware")
    open(out, "wb").write(img)
    print("boot loader", lg[0x3800:0x3806].decode(), "| service code", lg[0x381B:0x381F].decode())
    print("saved", out, "sha256", hashlib.sha256(img).hexdigest())
