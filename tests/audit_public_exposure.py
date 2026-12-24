#!/usr/bin/env python3
"""Scan trackable A20 history for secrets and private host details."""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys
import tomllib
from typing import Any


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]

PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "private-key",
        re.compile(r"BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY"),
    ),
    ("github-token", re.compile(r"(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})")),
    ("openai-token", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}")),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("windows-user-path", re.compile(r"C:\\Users\\liufe|/mnt/c/Users/liufe", re.I)),
    ("linux-user-path", re.compile(r"/home/liufe\b", re.I)),
    ("personal-username", re.compile(r"\bliufe\b", re.I)),
    ("private-lan-address", re.compile(r"\b192\.168\.50\.\d{1,3}\b")),
    ("private-hostname", re.compile(r"\bZ7000\b")),
    ("personal-id", re.compile(r"\b264088719\b")),
)

ACCEPTED_PUBLIC_METADATA: tuple[tuple[str, str, str], ...] = (
    (
        "build/build-linux.sh",
        "personal-username",
        "KBUILD_BUILD_USER=liufe",
    ),
    (
        "build/build-linux.sh",
        "private-hostname",
        "KBUILD_BUILD_HOST=Z7000",
    ),
)


def run(argv: list[str], cwd: pathlib.Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        argv,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def scan_line(
    source: str,
    path: str,
    line_no: int | None,
    text: str,
) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for kind, pattern in PATTERNS:
        if pattern.search(text):
            findings.append(
                {
                    "kind": kind,
                    "source": source,
                    "path": path,
                    "line": line_no,
                    "text": text[:500],
                }
            )
    return findings


def split_accepted_metadata(
    findings: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    accepted: list[dict[str, Any]] = []
    remaining: list[dict[str, Any]] = []
    for finding in findings:
        if any(
            finding["source"] == "superproject"
            and finding["path"] == path
            and finding["kind"] == kind
            and expected in finding["text"]
            for path, kind, expected in ACCEPTED_PUBLIC_METADATA
        ):
            accepted.append(finding)
        else:
            remaining.append(finding)
    return remaining, accepted


def private_components(root: pathlib.Path) -> list[dict[str, str]]:
    components: list[dict[str, str]] = []
    for path in sorted((root / "manifests/components").glob("*.toml")):
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        if data.get("a20_repository"):
            components.append(
                {
                    "id": str(data["id"]),
                    "base": str(data["base"]),
                    "commit": str(data["a20_commit"]),
                    "url": str(data["a20_repository"]),
                }
            )
    return components


def scan_superproject(root: pathlib.Path) -> tuple[list[dict[str, Any]], list[str]]:
    findings: list[dict[str, Any]] = []
    errors: list[str] = []
    listed = run(["git", "ls-files", "-z"], root)
    if listed.returncode != 0:
        return findings, [listed.stderr.strip() or "git ls-files failed"]
    for raw_path in listed.stdout.split("\0"):
        if not raw_path:
            continue
        if raw_path in (
            "tests/audit_public_exposure.py",
            "tests/test_public_exposure_audit.py",
        ):
            continue
        path = root / raw_path
        if not path.is_file():
            continue
        try:
            data = path.read_bytes()
        except OSError as exc:
            errors.append(f"{raw_path}: {exc}")
            continue
        if b"\0" in data:
            continue
        text = data.decode("utf-8", "replace")
        for line_no, line in enumerate(text.splitlines(), start=1):
            findings.extend(
                scan_line("superproject", raw_path, line_no, line)
            )
    return findings, errors


def scan_component(
    root: pathlib.Path,
    component: dict[str, str],
) -> tuple[list[dict[str, Any]], list[dict[str, str]], list[str]]:
    findings: list[dict[str, Any]] = []
    authors: list[dict[str, str]] = []
    errors: list[str] = []
    repo = root / "components" / component["id"]
    if not (repo / ".git").exists() and not (repo / ".git").is_file():
        return findings, authors, [f"missing repository: {repo}"]

    head = run(["git", "rev-parse", "HEAD"], repo)
    if head.returncode != 0:
        return findings, authors, [f"{component['id']}: cannot read HEAD"]
    if head.stdout.strip() != component["commit"]:
        errors.append(
            f"{component['id']}: HEAD {head.stdout.strip()} != "
            f"pinned {component['commit']}"
        )

    base = run(["git", "cat-file", "-e", f"{component['base']}^{{commit}}"], repo)
    if base.returncode != 0:
        return findings, authors, errors + [
            f"{component['id']}: missing base commit {component['base']}"
        ]

    log = run(
        [
            "git",
            "log",
            "--format=%H%x00%an%x00%ae",
            f"{component['base']}..{component['commit']}",
        ],
        repo,
    )
    if log.returncode != 0:
        errors.append(f"{component['id']}: git log failed")
    for line in log.stdout.splitlines():
        fields = line.split("\0")
        if len(fields) == 3:
            authors.append(
                {
                    "component": component["id"],
                    "commit": fields[0],
                    "name": fields[1],
                    "email": fields[2],
                }
            )

    patch = run(
        [
            "git",
            "diff",
            "--no-color",
            "--unified=0",
            component["base"],
            component["commit"],
        ],
        repo,
    )
    if patch.returncode != 0:
        errors.append(f"{component['id']}: git diff failed")
        return findings, authors, errors

    current_path = f"<{component['id']}>"
    for line in patch.stdout.splitlines():
        if line.startswith("diff --git "):
            match = re.match(r"diff --git a/(.*?) b/", line)
            current_path = match.group(1) if match else current_path
            continue
        if line.startswith("+++ b/"):
            current_path = line[6:]
            continue
        if line.startswith("+") and not line.startswith("+++"):
            findings.extend(
                scan_line(
                    component["id"],
                    current_path,
                    None,
                    line[1:],
                )
            )
    return findings, authors, errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=pathlib.Path, default=REPO_ROOT)
    parser.add_argument("--output", type=pathlib.Path)
    args = parser.parse_args(argv)

    root = args.root.resolve()
    super_findings, errors = scan_superproject(root)
    findings, accepted_metadata = split_accepted_metadata(super_findings)
    for item in accepted_metadata:
        item["reason"] = "required for byte-reproducible kernel build"
    authors: list[dict[str, str]] = []
    components = private_components(root)
    for component in components:
        c_findings, c_authors, c_errors = scan_component(root, component)
        findings.extend(c_findings)
        authors.extend(c_authors)
        errors.extend(c_errors)

    external_authors = [
        item
        for item in authors
        if not item["email"].endswith("@users.noreply.github.com")
    ]
    report = {
        "schema": 1,
        "components": components,
        "finding_count": len(findings),
        "findings": findings,
        "accepted_metadata_count": len(accepted_metadata),
        "accepted_metadata": accepted_metadata,
        "commit_author_count": len(authors),
        "non_noreply_author_count": len(external_authors),
        "non_noreply_authors": sorted(
            {
                (item["name"], item["email"])
                for item in external_authors
            }
        ),
        "errors": errors,
    }
    rendered = json.dumps(
        report,
        ensure_ascii=False,
        indent=2,
        sort_keys=True,
    )
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(
        f"public exposure audit: findings={len(findings)} "
        f"accepted_metadata={len(accepted_metadata)} "
        f"components={len(components)} "
        f"non_noreply_authors={len(report['non_noreply_authors'])} "
        f"errors={len(errors)}"
    )
    return 0 if not findings and not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
