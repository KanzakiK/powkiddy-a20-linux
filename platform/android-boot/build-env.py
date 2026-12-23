#!/usr/bin/env python3
"""Build the first 64 KiB of the Android A20 U-Boot env from a device backup."""

from __future__ import annotations

import argparse
import hashlib
import pathlib
import struct
import sys
import zlib

ENV_SIZE = 0x10000
PAYLOAD_SIZE = ENV_SIZE - 4

CHAIN_BOOTCMD = (
    b"bootcmd=mmc dev 1; mmc read 0x3000000 0x26c000 1; "
    b"if itest.b *0x3000000 == 0x42; then "
    b"mw.b 0x3000000 0 0x200; mmc write 0x3000000 0x26c000 1; run storeboot; fi; "
    b"if itest.b *0x3000000 == 0x43; then "
    b"mw.b 0x3000000 0 0x200; mmc write 0x3000000 0x26c000 1; run update; fi; "
    b"if mmc dev 0; then mmc dev 1; "
    b"mmc read 0x1000000 0x26a080 0x68f; go 0x1000000; "
    b"else mmc dev 1; run storeboot; fi"
)


def crc_ok(image: bytes) -> bool:
    if len(image) != ENV_SIZE:
        return False
    stored = struct.unpack_from("<I", image, 0)[0]
    return stored == (zlib.crc32(image[4:]) & 0xFFFFFFFF)


def parse_env(image: bytes) -> list[bytes]:
    if len(image) != ENV_SIZE:
        raise ValueError(f"env must be exactly {ENV_SIZE} bytes")
    if not crc_ok(image):
        raise ValueError("input env CRC32 is not valid")

    payload = image[4:]
    end = payload.find(b"\x00\x00")
    if end < 0:
        raise ValueError("env variable list has no double-NUL terminator")

    entries = [entry for entry in payload[:end].split(b"\x00") if entry]
    if not entries:
        raise ValueError("env has no variables")
    return entries


def build_chain_env(image: bytes) -> bytes:
    entries = parse_env(image)
    output: list[bytes] = []
    replaced = 0

    for entry in entries:
        if entry.startswith(b"bootcmd="):
            output.append(CHAIN_BOOTCMD)
            replaced += 1
        else:
            output.append(entry)

    if replaced != 1:
        raise ValueError(f"expected exactly one bootcmd, found {replaced}")

    body = b"\x00".join(output) + b"\x00\x00"
    if len(body) > PAYLOAD_SIZE:
        raise ValueError("updated env does not fit in 64 KiB")

    payload = body + b"\x00" * (PAYLOAD_SIZE - len(body))
    crc = zlib.crc32(payload) & 0xFFFFFFFF
    result = struct.pack("<I", crc) + payload

    roundtrip = parse_env(result)
    bootcmd = [entry for entry in roundtrip if entry.startswith(b"bootcmd=")]
    if len(bootcmd) != 1 or bootcmd[0] != CHAIN_BOOTCMD:
        raise AssertionError("generated env failed bootcmd verification")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Patch the first 64 KiB of an A20 Android U-Boot env backup"
    )
    parser.add_argument("--input", required=True, type=pathlib.Path)
    parser.add_argument("--output", required=True, type=pathlib.Path)
    parser.add_argument(
        "--expected-md5",
        help="optional expected MD5 of the generated image",
    )
    args = parser.parse_args()

    raw = args.input.read_bytes()
    if len(raw) < ENV_SIZE:
        raise SystemExit(f"input is shorter than {ENV_SIZE} bytes")

    result = build_chain_env(raw[:ENV_SIZE])
    digest = hashlib.md5(result).hexdigest()

    if args.expected_md5 and digest != args.expected_md5.lower():
        raise SystemExit(
            f"generated MD5 mismatch: got {digest}, expected {args.expected_md5.lower()}"
        )

    args.output.write_bytes(result)
    print(f"wrote {args.output}: {len(result)} bytes, md5={digest}")
    print(CHAIN_BOOTCMD.decode("ascii"))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1)
