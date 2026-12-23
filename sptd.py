"""Minimal Windows SCSI pass-through (IOCTL_SCSI_PASS_THROUGH_DIRECT) helper.
Returns (data, scsi_status, sense_bytes)."""
import ctypes, ctypes.wintypes as w

IOCTL_SCSI_PASS_THROUGH_DIRECT = 0x4D014


class SPTD(ctypes.Structure):
    _fields_ = [("Length", w.USHORT), ("ScsiStatus", ctypes.c_ubyte), ("PathId", ctypes.c_ubyte),
                ("TargetId", ctypes.c_ubyte), ("Lun", ctypes.c_ubyte), ("CdbLength", ctypes.c_ubyte),
                ("SenseInfoLength", ctypes.c_ubyte), ("DataIn", ctypes.c_ubyte), ("DataTransferLength", w.ULONG),
                ("TimeOutValue", w.ULONG), ("DataBuffer", ctypes.c_void_p), ("SenseInfoOffset", w.ULONG),
                ("Cdb", ctypes.c_ubyte * 16)]


class SPTDS(ctypes.Structure):
    _fields_ = [("sptd", SPTD), ("Filler", w.ULONG), ("Sense", ctypes.c_ubyte * 32)]


k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.CreateFileW.restype = w.HANDLE
k32.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, ctypes.c_void_p, w.DWORD, w.DWORD, w.HANDLE]
k32.DeviceIoControl.argtypes = [w.HANDLE, w.DWORD, ctypes.c_void_p, w.DWORD, ctypes.c_void_p, w.DWORD,
                                ctypes.POINTER(w.DWORD), ctypes.c_void_p]
k32.CloseHandle.argtypes = [w.HANDLE]

DATA_OUT, DATA_IN, DATA_NONE = 0, 1, 2


def open_drive(letter):
    h = k32.CreateFileW("\\\\.\\%s:" % letter, 0xC0000000, 3, None, 3, 0, None)
    if h in (None, -1, 0xFFFFFFFFFFFFFFFF):
        raise OSError("open %s: failed, err %d" % (letter, ctypes.get_last_error()))
    return h


def close(h):
    k32.CloseHandle(h)


def cmd(h, cdb, n=0, direction=DATA_IN, out_data=None, timeout=15):
    """Send CDB. For DATA_OUT pass out_data bytes."""
    if direction == DATA_OUT:
        n = len(out_data)
        buf = ctypes.create_string_buffer(bytes(out_data), n)
    else:
        buf = ctypes.create_string_buffer(max(n, 1))
    s = SPTDS()
    s.sptd.Length = ctypes.sizeof(SPTD); s.sptd.CdbLength = len(cdb); s.sptd.SenseInfoLength = 32
    s.sptd.DataIn = direction if n else DATA_NONE
    s.sptd.DataTransferLength = n; s.sptd.TimeOutValue = timeout
    s.sptd.DataBuffer = ctypes.cast(buf, ctypes.c_void_p) if n else None
    s.sptd.SenseInfoOffset = SPTDS.Sense.offset
    for i, b in enumerate(cdb):
        s.sptd.Cdb[i] = b
    ret = w.DWORD()
    ok = k32.DeviceIoControl(h, IOCTL_SCSI_PASS_THROUGH_DIRECT, ctypes.byref(s), ctypes.sizeof(s),
                             ctypes.byref(s), ctypes.sizeof(s), ctypes.byref(ret), None)
    if not ok:
        return None, -1, b"ioctl err %d" % ctypes.get_last_error()
    sense = bytes(s.Sense)
    data = buf.raw[: s.sptd.DataTransferLength] if direction == DATA_IN else b""
    return data, s.sptd.ScsiStatus, sense


def sense_str(sense):
    if not sense or len(sense) < 14 or isinstance(sense, bytes) and sense.startswith(b"ioctl"):
        return str(sense)
    return "SK=%X ASC=%02X ASCQ=%02X" % (sense[2] & 0xF, sense[12], sense[13])


def read_buffer(h, mode, buf_id, offset, length, timeout=15):
    cdb = [0x3C, mode & 0x1F, buf_id, (offset >> 16) & 0xFF, (offset >> 8) & 0xFF, offset & 0xFF,
           (length >> 16) & 0xFF, (length >> 8) & 0xFF, length & 0xFF, 0]
    return cmd(h, cdb, length, DATA_IN, timeout=timeout)
