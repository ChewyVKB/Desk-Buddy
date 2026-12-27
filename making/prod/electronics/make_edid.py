"""Makes a small EDID (the note a screen gives the computer about itself) for the Waveshare 5.5 inch 1440x2560 panel.
Timing: the maker's own line, hdmi_timings=1440 0 10 10 140 2560 0 11 2 2 0 0 0 50 0 206000000 3.
Not tried on the real panel. Run: python make_edid.py  -> buddy-1440x2560.bin (128 bytes)"""
import pathlib
HA, HFP, HS, HBP = 1440, 10, 10, 140
VA, VFP, VS, VBP = 2560, 11, 2, 2
CLOCK, WMM, HMM = 206_000_000, 69, 122                      # the panel stands upright, as the maker drives it
hb, vb, c = HFP + HS + HBP, VFP + VS + VBP, CLOCK // 10_000
dtd = bytes([c & 255, c >> 8, HA & 255, hb & 255, (HA >> 8) << 4 | hb >> 8, VA & 255, vb & 255, (VA >> 8) << 4 | vb >> 8,
             HFP & 255, HS & 255, (VFP & 15) << 4 | VS & 15, (HFP >> 8) << 6 | (HS >> 8) << 4 | (VFP >> 4) << 2 | VS >> 4,
             WMM & 255, HMM & 255, (WMM >> 8) << 4 | HMM >> 8, 0, 0, 0x1E])          # separate syncs, both positive
name = bytes([0, 0, 0, 0xFC, 0]) + b"DeskBuddy5.5\n"
limits = bytes([0, 0, 0, 0xFD, 0, 49, 51, 128, 130, 21, 0, 10]) + b" " * 6            # 49-51 Hz, 128-130 kHz, 210 MHz
blank = bytes([0, 0, 0, 0x10]) + bytes(14)
maker = (ord("D") - 64) << 10 | (ord("B") - 64) << 5 | (ord("Y") - 64)
e = (b"\x00" + b"\xff" * 6 + b"\x00" + maker.to_bytes(2, "big") + (0x55).to_bytes(2, "little") + bytes(4) + bytes([1, 36, 1, 3])
     + bytes([0x80, 7, 12, 120, 0x02]) + bytes([0xEE, 0x91, 0xA3, 0x54, 0x4C, 0x99, 0x26, 0x0F, 0x50, 0x54])
     + bytes(3) + b"\x01\x01" * 8 + dtd + name + limits + blank + b"\x00")
assert len(e) == 127
e += bytes([-sum(e) & 255])
out = pathlib.Path(__file__).with_name("buddy-1440x2560.bin"); out.write_bytes(e)
# read it back like a computer would
d = out.read_bytes(); t = d[54:72]
assert len(d) == 128 and sum(d) % 256 == 0 and d[:8] == bytes.fromhex("00ffffffffffff00")
clk = (t[0] | t[1] << 8) * 10_000; ha = t[2] | (t[4] >> 4) << 8; hbl = t[3] | (t[4] & 15) << 8; va = t[5] | (t[7] >> 4) << 8; vbl = t[6] | (t[7] & 15) << 8
hfp = t[8] | (t[11] >> 6) << 8; hs = t[9] | (t[11] >> 4 & 3) << 8; vfp = t[10] >> 4 | (t[11] >> 2 & 3) << 4; vs = t[10] & 15 | (t[11] & 3) << 4
print(f"{ha}x{va} at {clk/(ha+hbl)/(va+vbl):.2f} Hz, clock {clk/1e6} MHz, h {hfp}/{hs}/{hbl-hfp-hs}, v {vfp}/{vs}/{vbl-vfp-vs}, {len(d)} bytes, checksum ok")
assert (ha, va, hfp, hs, hbl - hfp - hs, vfp, vs, vbl - vfp - vs, clk) == (HA, VA, HFP, HS, HBP, VFP, VS, VBP, CLOCK)
