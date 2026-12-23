# Pioneer DVR-S21 firmware on an LG GH24NSC0

Scripts for putting the main firmware of a Pioneer DVR-S21 (PR00) on an LG GH24NSC0 DVD writer, while keeping the LG drive's own boot loader, serial number and calibration.

**Why:** with LG firmware, my two GH24NSC0s could return blocks of zeros **with no error** when any copy of MakeMKV started or scanned while they were reading. The rip looked fine but had holes in it. With the Pioneer firmware, one full test rip on each drive was identical to a known good copy while scans ran the whole time.

## Read this first

- **This can permanently kill your drive.** If the new firmware starts and then hangs, I know of no way to recover it over USB.
- **It has been done on two drives only:** one GH24NSC0 LK00 (MT1862, service code NSC0, board JR20) and one GH24NSC0 LI00 (MT186A, NSD0, JR22).
- **Restoring the original LG firmware has never been tried.** Burning and CDs are untested too.
- **There are no firmware files here, and please don't post yours.** Firmware is copyrighted, and a dump contains your drive's serial number and calibration. You need your own dump from a Pioneer DVR-S21 with firmware PR00.
- **Never write a complete image from another drive.** It would overwrite your drive's calibration.
- No warranty. You do this at your own risk.

## What you need

- Windows, Python 3 (no extra packages), and probably an administrator prompt
- An LG GH24NSC0 with firmware LK00 or LI00
- A Pioneer DVR-S21 with firmware PR00, to dump
- MakeMKV, only for `scan_test.py`

## Files

| File | What it does | Writes to the drive? |
|---|---|---|
| `dump.py` | Reads the drive's whole 1 MiB flash three times and saves it if all reads match | No |
| `build_hybrid.py` | Combines the two dumps into one image | No, works on files only |
| `flash.py` | Checks everything, then writes the image if you add `--write` | **Only with `--write`** |
| `scan_test.py` | Reads a DVD while MakeMKV scans run, and counts false blanks | No |
| `sptd.py` | Sends SCSI commands through Windows; used by the others | - |

## Steps

The examples use `X` for the LG and `P` for the Pioneer.

1. **See if your drive has the fault.** Put in a DVD and run:
   ```
   python scan_test.py X
   ```
2. **Dump both drives.** Keep the LG dump somewhere safe, because it is your only backup.
   ```
   python dump.py X lg_backup.bin
   python dump.py P pioneer.bin
   ```
3. **Build the image.**
   ```
   python build_hybrid.py lg_backup.bin pioneer.bin hybrid.bin
   ```
4. **Close MakeMKV and anything else that uses optical drives.** Unplug the other optical drives, open the LG's tray and take the disc out.
5. **Run the check.** This writes nothing.
   ```
   python flash.py X hybrid.bin lg_backup.bin
   ```
6. **Flash.** It took about 10 seconds on my drives. Don't touch the power or USB cable until the read-back has finished.
   ```
   python flash.py X hybrid.bin lg_backup.bin --write
   ```
7. **Test.** Run `scan_test.py` again, then rip a disc you already have a good copy of and compare the two.

The drive then identifies itself as `PIONEER DVD-RW DVR-S21 PR00`.

## What goes into the image

| Flash range | Contents | Taken from |
|---|---|---|
| 0x00000-0x06FFF | Boot loader | LG drive |
| 0x07000-0xEDFFF | Main firmware (compressed) | Pioneer |
| 0xEE000-0xEE069 | Serial number and unit data | LG drive |
| 0xEE06A-0xEE06B | Checksum: 16-bit sum of little-endian words, 0x07000-0xEDFFF | Recalculated |
| 0xEE06C-0xEEFFF | ID block | LG drive, last revision digit raised by one |
| 0xEF000-0xFFFFF | Calibration and pickup data | LG drive |

The write sequence follows LG's signed GH24NSD5 updater. It is described at the top of `flash.py`.

## Test results

| Drive | With LG firmware | With Pioneer firmware |
|---|---|---|
| LK00 | 69 false blank blocks in one full read during scans | Full MakeMKV rip during 25 scans: no blanks, MD5 identical to the good copy |
| LI00 | 11 holes (352 sectors) in one MakeMKV rip | Full MakeMKV rip during 19 scans: no blanks, MD5 identical to the good copy |

That is one disc per drive, with no more than two optical drives connected. The drives still pause for about 3 seconds at a time during scans, but the data has been correct.

## How these scripts were tested

These are cleaned-up versions of the scripts I used. `build_hybrid.py` produces exactly the two images I flashed. Against a simulated drive, `flash.py` sends exactly the same write commands as the script I used on the LK00 drive. **The cleaned-up versions themselves have not been run on a real drive yet.**

The firmware analysis and scripts were made with the help of Claude Code.
