#!/usr/bin/env python3
"""Generate synthetic sample files (no real song data)."""
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))


def make_rbff():
    """Minimal synthetic RBFF v13 header (no notes)."""
    b = bytearray()
    b += b"RBFF"                        # 0   magic
    b += struct.pack("<I", 13)          # 4   version
    b += b"\x00" * 8                    # 8..15 reserved
    b += struct.pack("<f", 150.0)       # 16  BPM
    b += (60000).to_bytes(3, "little")  # 20  duration ms
    b += b"\x00"                        # 23  reserved
    b += b"\x00" * 4                    # 24..27 reserved
    b += struct.pack("<H", 0)           # 28  note count
    b += b"\x00"                        # 30  bpm change count
    b += b"\x00"                        # 31  reserved
    b += struct.pack("<H", 0)           # 32  independent notes
    b += b"\x00" * 2                    # 34..35 reserved
    b += struct.pack("<H", 0)           # 36  slide count
    b += b"\x00" * 6                    # 38..43 reserved
    assert len(b) == 44
    b += b"\x00" * 16                   # empty record area
    with open(os.path.join(HERE, "example_note_bas.rbff"), "wb") as f:
        f.write(b)


def make_plist():
    text = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>ID</key>
	<integer>123456789</integer>
	<key>Version</key>
	<integer>1</integer>
	<key>MusicName</key>
	<string>Example Song</string>
	<key>MusicNameHira</key>
	<string>Example Song</string>
	<key>MusicNameRoman</key>
	<string>Example Song</string>
	<key>ArtistName</key>
	<string>Example Artist</string>
	<key>ArtistNameHira</key>
	<string>Example Artist</string>
	<key>ArtistNameRoman</key>
	<string>Example Artist</string>
	<key>Basic</key>
	<integer>1</integer>
	<key>Medium</key>
	<integer>2</integer>
	<key>Hard</key>
	<integer>3</integer>
	<key>BpmMin</key>
	<integer>150</integer>
	<key>BpmMax</key>
	<integer>150</integer>
</dict>
</plist>
"""
    with open(os.path.join(HERE, "example_info.plist"), "w", encoding="utf-8") as f:
        f.write(text)


if __name__ == "__main__":
    make_rbff()
    make_plist()
    print("samples written")
