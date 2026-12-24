#!/usr/bin/env python3
"""Upload and run reversible live acceptance scenarios over SSH."""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
REMOTE_SCRIPT = REPO_ROOT / "tests/board_live_acceptance.py"
REMOTE_PATH = "/tmp/a20-board-live-acceptance.py"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--host",
        default=os.environ.get("A20_SSH_HOST", "lordos@192.168.42.1"),
    )
    parser.add_argument(
        "--password-env",
        default="A20_SSH_PASSWORD",
        help="environment variable containing the SSH/sudo password",
    )
    parser.add_argument(
        "--known-hosts",
        default=os.environ.get("A20_KNOWN_HOSTS", "/tmp/a20-known-hosts"),
    )
    parser.add_argument(
        "--suites",
        default="ui,locale,power,display,audio,apps",
    )
    parser.add_argument(
        "--report",
        type=pathlib.Path,
        default=pathlib.Path("out/a20-live-acceptance.json"),
    )
    args = parser.parse_args()

    password = os.environ.get(args.password_env)
    env = dict(os.environ)
    prefix: list[str] = []
    if password:
        sshpass = shutil.which("sshpass")
        if not sshpass:
            raise SystemExit("sshpass is required when a password env is set")
        env["SSHPASS"] = password
        prefix = [sshpass, "-e"]
    else:
        prefix = []

    ssh_options = [
        "-o",
        "StrictHostKeyChecking=no",
        "-o",
        f"UserKnownHostsFile={args.known_hosts}",
    ]
    scp = subprocess.run(
        [
            *prefix,
            "scp",
            "-q",
            *ssh_options,
            str(REMOTE_SCRIPT),
            f"{args.host}:{REMOTE_PATH}",
        ],
        env=env,
        check=False,
        text=True,
    )
    if scp.returncode != 0:
        raise SystemExit(scp.returncode)

    command = (
        "sudo -S -p '' python3 "
        f"{REMOTE_PATH} --suites {args.suites}"
    )
    result = subprocess.run(
        [*prefix, "ssh", "-T", *ssh_options, args.host, command],
        env=env,
        input=(password + "\n") if password else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    try:
        report = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        sys.stderr.write(result.stderr)
        sys.stderr.write(result.stdout)
        raise SystemExit(f"invalid remote JSON: {exc}") from exc

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)
        + "\n",
        encoding="utf-8",
    )
    print(f"wrote {args.report}")
    print(f"boot_id={report.get('boot_id')} status={report.get('status')}")
    for item in report.get("results", []):
        if item.get("status") == "pass":
            detail = item.get("detail", "")
            print(f"PASS {item['name']} {detail}")
        else:
            print(f"FAIL {item['name']} {item.get('error') or item.get('detail')}")
    if result.returncode != 0 or report.get("status") != "pass":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
