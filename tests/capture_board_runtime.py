#!/usr/bin/env python3
"""Collect the read-only A20 runtime contract over SSH."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import time

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
PROBE = REPO_ROOT / "tests/board_runtime_probe.py"
sys.path.insert(0, str(REPO_ROOT / "tests"))

from audit_runtime_contract import audit_report, format_summary  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--host",
        default=os.environ.get("A20_SSH_HOST", "root@192.168.42.1"),
    )
    parser.add_argument(
        "--key",
        default=os.environ.get(
            "A20_SSH_KEY",
            str(pathlib.Path.home() / ".ssh" / "id_ed25519"),
        ),
    )
    parser.add_argument(
        "--known-hosts",
        default=os.environ.get("A20_KNOWN_HOSTS"),
    )
    parser.add_argument("--connect-timeout", type=int, default=6)
    parser.add_argument(
        "--settle-seconds",
        type=float,
        default=None,
        help=(
            "wait before probing; defaults to 60 for candidate and 0 "
            "for reference"
        ),
    )
    parser.add_argument(
        "--mode",
        choices=("reference", "candidate"),
        default="reference",
        help="reference classifies user overrides; candidate enforces them",
    )
    parser.add_argument("--skip-audit", action="store_true")
    parser.add_argument(
        "--report",
        type=pathlib.Path,
        default=pathlib.Path("out/a20-runtime-contract-baseline.json"),
    )
    args = parser.parse_args()

    settle = args.settle_seconds
    if settle is None:
        settle = 60.0 if args.mode == "candidate" else 0.0
    if settle > 0:
        print(f"waiting {settle:.1f}s for startup state to settle")
        time.sleep(settle)

    ssh = [
        "ssh",
        "-o",
        "BatchMode=yes",
        "-o",
        f"ConnectTimeout={args.connect_timeout}",
    ]
    if args.known_hosts:
        ssh += ["-o", f"UserKnownHostsFile={args.known_hosts}"]
    ssh += ["-i", args.key, args.host, "python3", "-"]

    probe_bytes = PROBE.read_bytes()
    result = subprocess.run(
        ssh,
        input=probe_bytes,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        print(result.stderr.decode("utf-8", "replace"), end="")
        raise SystemExit(result.returncode)

    try:
        report = json.loads(result.stdout.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SystemExit(f"invalid probe JSON: {exc}") from exc

    report["capture"] = {
        "host": args.host,
        "probe_sha256": hashlib.sha256(probe_bytes).hexdigest(),
        "read_only": True,
    }

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)
        + "\n",
        encoding="utf-8",
    )
    audit_path = args.report.with_suffix(".audit.json")
    audit = audit_report(report, mode=args.mode)
    audit_path.write_text(
        json.dumps(audit, ensure_ascii=False, indent=2, sort_keys=True)
        + "\n",
        encoding="utf-8",
    )

    commands = report.get("commands", {})
    retroarch = commands.get("retroarch", {})
    ra = report.get("retroarch", {})
    effective = ra.get("effective_sw_gl", {}).get("values", {})
    symlinks = report.get("symlinks", {}).get("/usr/local", [])
    print(f"wrote {args.report}")
    print(f"boot_id={report['identity']['boot_id']}")
    print(f"retroarch.which={retroarch.get('which')}")
    print(f"retroarch.realpath={retroarch.get('file', {}).get('realpath')}")
    print(f"menu_driver={effective.get('menu_driver')}")
    print(f"user_language={effective.get('user_language')}")
    print(f"assets_directory={effective.get('assets_directory')}")
    print(f"usr_local_symlinks={len(symlinks)}")
    if not args.skip_audit:
        print(format_summary(audit))
        print(f"wrote {audit_path}")
        if audit["status"] != "pass":
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
