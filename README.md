# Pioneer DVR-S21 firmware on an LG GH24NSC0

Scripts for putting the main firmware of a Pioneer DVR-S21 (PR00) on an LG GH24NSC0 DVD writer, while keeping the LG drive's own boot loader, serial number and calibration.

**Why:** with LG firmware, my two GH24NSC0s could return blocks of zeros **with no error** when any copy of MakeMKV started or scanned while they were reading. The rip looked fine but had holes in it. With the Pioneer firmware, one full test rip on each drive was identical to a known good copy while scans ran the whole time, and a second rip on each had no blank sectors with 13 drives ripping at once.

**Who this is for:** anyone with a GH24NSC0 that has the same fault and who wants to try the same fix on their own drive. I'm sharing what I learned, the scripts and the test results so you don't have to work it all out again.

## My experience

I rip my DVD collection with about 14 USB optical drives running at once. My two GH24NSC0s kept producing rips with missing data, while my four Pioneer DVR-S21s never showed this fault.

- **Finding the cause.** At first the holes looked random, and it was easy to blame the discs. But reading the same spot again gave the right data. In one test on both drives I counted 48 false blanks: all of them came during MakeMKV scans, and none came between scans. MakeMKV probes every optical drive when it starts or scans, including drives that are busy.
- **What didn't help.** MakeMKV's `--noscan`, `disc:N` and `dev:X:` options still disturbed the other drives. **I could not turn off LG's "Jamless Play".** I suspected it because it is meant to keep playback going past bad spots. I sent the command that switches it off on some LG Blu-ray drives, but both LG firmwares rejected it with an error (05/24/00), and I found no switch for it in the LG or Pioneer firmware. So I can't say whether Jamless Play is the cause. I found no official firmware update for this model.
- **Why the Pioneer firmware.** The DVR-S21 is a rebadged LG. Its boot loader contains the name GH24NSD0, and my LI00 drive is on that same platform.
- **The first drive (LI00).** It was the closer match, so I flashed it first. It worked, and a full rip during scans came out perfect.
- **The second drive (LK00).** Same model name, but an older chip and board. I first checked that its boot loader would unpack the Pioneer firmware. It was still a gamble, and it worked too.
- **If you don't want to flash.** Don't start or scan with MakeMKV while the drive is reading, or use a reader that re-reads every all-zero 16-sector block. That gave me a perfect copy from the LK00 drive on its original firmware.

If you try this, please open an issue and say how it went, good or bad. Include the firmware version and the service code on the label, but not your serial number or any firmware files.

## Read this first

> ### ⚠️ Don't flash a firmware dump straight onto another drive. Use the scripts to build one for your drive.
>
> **Calibration belongs to one individual drive.** It is set for that drive's own laser and pickup, so treat it as different on every drive, **even two of the same model**, LG or Pioneer.
>
> - ❌ **Don't:** take the exact firmware file dumped from one drive and flash it onto another. It carries the first drive's calibration and serial number, would overwrite your drive's own, and your drive may no longer read discs.
> - ✅ **Do:** dump your own LG drive with `dump.py`, then run `build_hybrid.py`. It makes a new image for that one drive: **your drive's own calibration, serial number and boot loader are copied in from your dump**, and only the main firmware comes from the Pioneer.
>
> `flash.py` compares the image with your backup and with the drive itself, and refuses to write if the calibration, serial number or boot loader doesn't match. Build a separate image for each drive, and keep your original dump: it is the only copy of your drive's calibration.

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

## Which drive do you have?

Both drives are sold as GH24NSC0 but are different inside. **These instructions cover both.** To see your firmware version, open Windows Device Manager, then the drive's Properties > Details > Hardware Ids; it ends in `LK00` or `LI00`. `build_hybrid.py` also prints the boot loader and service code from your dump, and stops if the firmware is not one of these two.

| | Drive A | Drive B |
|---|---|---|
| Firmware before | **LK00** | **LI00** |
| Front of mine | Silver M-Disc, LG and Super Multi logos | All-black cover with just the M-Disc and LG logos |
| Made | Nov 2014 firmware | Jun 2015 firmware |
| Boot loader / service code / board | MT1862 / NSC0 / JR20 | MT186A / NSD0 / JR22 |
| Same platform as the Pioneer DVR-S21? | No, an older one | Yes |
| Risk | **Higher** | Lower, but still real |
| Revision in the image you build | LK01 | LI01 |
| Result on my drive | Works | Works |

**The commands are the same for both drives.** `build_hybrid.py` keeps your own drive's boot loader, serial number and calibration, so what differs is the backup you feed it:

- **Drive A (LK00):** use the LK00 drive's own dump as `lg_backup.bin`. Its boot loader unpacks the Pioneer firmware even though the platform is older, but the two firmwares use slightly different chip registers. Mine worked; that's one drive.
- **Drive B (LI00):** use the LI00 drive's own dump as `lg_backup.bin`. If you have both drives, flash this one first.
- **Never use one drive's image on the other**, even if both are GH24NSC0s. Build a separate image for each.
- **Any other firmware version or service code:** not tested. Don't assume it works.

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

Those test rips were done with no more than two optical drives connected.

**With everything running:** both flashed drives then ripped a different full DVD each while 11 other drives were ripping, and MakeMKV was started 15 more times on the other drives. Neither rip had read errors or blank sectors in the video files. There was no older copy to compare these with.

That is still only two full discs per drive. The drives still pause for about 3 seconds at a time during scans, but the data has been correct.

## How these scripts were tested

These are cleaned-up versions of the scripts I used. `build_hybrid.py` produces exactly the two images I flashed. Against a simulated drive, `flash.py` sends exactly the same write commands as the script I used on the LK00 drive. **The cleaned-up versions themselves have not been run on a real drive yet.**

The firmware analysis and scripts were made with the help of Claude Code.

## Licence

The scripts and text are under the [MIT licence](LICENSE). It does not cover any Pioneer or LG firmware.
