#!/usr/bin/env python3
"""Prepare an update PR for the latest stable AWS Credential Daemon release."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[2]
API_URL = "https://api.github.com/repos/aws/credential-daemon/releases/latest"
ASSET_BASE = "https://github.com/aws/credential-daemon/releases/download/"
KEYS_PATH = ROOT / ".copr" / "KEYS"
EXPECTED_FINGERPRINT = "91AA53FE815B7D0DC20D1467189A6EBAE4B4D2A4"
ARCHIVES = (("x86_64", "x64"), ("aarch64", "aarch64"))
MAX_DOWNLOAD_BYTES = 64 * 1024 * 1024


def download(url: str, *, api: bool = False) -> bytes:
    headers = {"User-Agent": "aws-credential-daemon-copr-release-check"}
    token = os.environ.get("GITHUB_TOKEN")
    if api and token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(url, headers=headers)
    with urlopen(request, timeout=120) as response:
        data = response.read(MAX_DOWNLOAD_BYTES + 1)
    if len(data) > MAX_DOWNLOAD_BYTES:
        raise ValueError(f"Upstream download exceeds the size limit: {url}")
    return data


def run_gpg(args: list[str], *, homedir: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["gpg", "--no-options", "--homedir", str(homedir), "--batch", *args],
        check=True,
        capture_output=True,
        text=True,
    )


def verify_signer(homedir: Path) -> None:
    run_gpg(["--import", str(KEYS_PATH)], homedir=homedir)
    result = run_gpg(["--with-colons", "--fingerprint"], homedir=homedir)
    fingerprints = [
        fields[9]
        for line in result.stdout.splitlines()
        if line.startswith("fpr:")
        for fields in [line.split(":")]
        if len(fields) > 9
    ]
    if EXPECTED_FINGERPRINT not in fingerprints:
        raise ValueError("Pinned AWS Credential Daemon signing key fingerprint is missing")


def verify_signature(homedir: Path, signature_path: Path, archive_path: Path) -> None:
    result = run_gpg(
        [
            "--status-fd=1",
            "--verify",
            str(signature_path),
            str(archive_path),
        ],
        homedir=homedir,
    )
    valid_signers = [
        fields
        for line in result.stdout.splitlines()
        if line.startswith("[GNUPG:] VALIDSIG ")
        for fields in [line.split()]
    ]
    if not any(EXPECTED_FINGERPRINT in fields[2:] for fields in valid_signers):
        raise ValueError("Upstream signature was not made by the pinned AWS signing key")


def archive_member(archive: tarfile.TarFile, name: str) -> bytes:
    try:
        member = archive.getmember(name)
    except KeyError as error:
        raise ValueError(f"Missing expected file in upstream archive: {name}") from error
    if not member.isfile() or member.size > MAX_DOWNLOAD_BYTES:
        raise ValueError(f"Unexpected archive entry: {name}")
    stream = archive.extractfile(member)
    if stream is None:
        raise ValueError(f"Could not read archive entry: {name}")
    return stream.read(MAX_DOWNLOAD_BYTES + 1)


def verify_embedded_checksums(archive_data: bytes, platform: str) -> None:
    prefix = f"credsd-linux-{platform}-tpm/"
    try:
        with tarfile.open(fileobj=BytesIO(archive_data), mode="r:gz") as archive:
            for binary in ("creds", "credsd"):
                checksum_data = archive_member(archive, prefix + f"{binary}.sha256")
                binary_data = archive_member(archive, prefix + binary)
                lines = checksum_data.decode("ascii").splitlines()
                if len(lines) != 1:
                    raise ValueError(f"Unexpected checksum file for {binary}")
                fields = lines[0].split()
                if len(fields) != 2 or fields[1] != binary:
                    raise ValueError(f"Malformed checksum file for {binary}")
                actual = hashlib.sha256(binary_data).hexdigest()
                if actual != fields[0]:
                    raise ValueError(f"Upstream archive checksum failed for {binary}")
    except (tarfile.TarError, UnicodeDecodeError) as error:
        raise ValueError(f"Invalid upstream tarball for {platform}: {error}") from error


def version_tuple(version: str) -> tuple[int, ...]:
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError(f"Unsupported stable version format: {version}")
    return tuple(int(part) for part in version.split("."))


def replace_once(text: str, pattern: str, replacement: str, label: str) -> str:
    result, count = re.subn(pattern, replacement, text, count=1, flags=re.MULTILINE)
    if count != 1:
        raise ValueError(f"Expected one {label}; found {count}")
    return result


def get_current_version(spec: str, makefile: str) -> str:
    spec_match = re.search(r"^Version:\s+(\S+)$", spec, re.MULTILINE)
    make_match = re.search(r"^version := (\S+)$", makefile, re.MULTILINE)
    if not spec_match or not make_match:
        raise ValueError("Could not read the package version from the spec and Makefile")
    if spec_match.group(1) != make_match.group(1):
        raise ValueError("Spec and COPR Makefile versions differ; refusing to update")
    version_tuple(spec_match.group(1))
    return spec_match.group(1)


def release_assets(release: dict, tag: str) -> dict[str, dict]:
    by_name = {asset.get("name"): asset for asset in release.get("assets", [])}
    expected_names = []
    for _, platform in ARCHIVES:
        archive = f"credsd-linux-{platform}-tpm.tar.gz"
        expected_names.extend((archive, f"{archive}.sig"))

    result = {}
    for name in expected_names:
        asset = by_name.get(name)
        if not asset:
            raise ValueError(f"Missing expected upstream asset: {name}")
        expected_url = f"{ASSET_BASE}{tag}/{name}"
        if asset.get("browser_download_url") != expected_url:
            raise ValueError(f"Unexpected upstream download URL for {name}")
        result[name] = asset
    return result


def update_hashes(spec: str, x64_hash: str, aarch64_hash: str) -> str:
    matches = list(
        re.finditer(r"^%global upstream_sha256 [0-9a-f]{64}$", spec, re.MULTILINE)
    )
    if len(matches) != 2:
        raise ValueError(f"Expected two architecture checksum lines; found {len(matches)}")
    x86_marker = spec.find("%ifarch x86_64")
    else_marker = spec.find("%else", x86_marker)
    if x86_marker < 0 or else_marker < 0:
        raise ValueError("Could not identify architecture checksum blocks in the spec")
    if not (x86_marker < matches[0].start() < else_marker < matches[1].start()):
        raise ValueError("Architecture checksum lines are not in the expected order")

    replacements = (x64_hash, aarch64_hash)
    for match, digest in reversed(list(zip(matches, replacements, strict=True))):
        spec = spec[: match.start()] + f"%global upstream_sha256 {digest}" + spec[match.end() :]
    return spec


def main() -> int:
    release = json.loads(download(API_URL, api=True))

    if release.get("draft") or release.get("prerelease"):
        raise ValueError("GitHub returned a draft or pre-release as the latest release")

    tag = release.get("tag_name", "")
    if not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
        raise ValueError(f"Unsupported stable release tag: {tag!r}")
    version = tag.removeprefix("v")
    new_version = version_tuple(version)

    spec_path = ROOT / "aws-credential-daemon.spec"
    makefile_path = ROOT / ".copr" / "Makefile"
    spec = spec_path.read_text()
    makefile = makefile_path.read_text()
    current = get_current_version(spec, makefile)
    current_version = version_tuple(current)

    if new_version == current_version:
        print("updated=false")
        print(f"version={current}")
        print(f"release_url={release.get('html_url', '')}")
        return 0
    if new_version < current_version:
        raise ValueError(f"Latest upstream version {version} is older than packaged version {current}")

    assets = release_assets(release, tag)
    hashes: dict[str, str] = {}
    with tempfile.TemporaryDirectory(prefix="credsd-release-check-") as temp_dir:
        temp_path = Path(temp_dir)
        gpg_home = temp_path / "gnupg"
        gpg_home.mkdir(mode=0o700)
        verify_signer(gpg_home)

        for arch, platform in ARCHIVES:
            archive_name = f"credsd-linux-{platform}-tpm.tar.gz"
            signature_name = f"{archive_name}.sig"
            archive_data = download(assets[archive_name]["browser_download_url"])
            signature_data = download(assets[signature_name]["browser_download_url"])
            digest = hashlib.sha256(archive_data).hexdigest()

            published_digest = assets[archive_name].get("digest")
            if published_digest and published_digest != f"sha256:{digest}":
                raise ValueError(f"GitHub's asset digest does not match {archive_name}")

            archive_path = temp_path / archive_name
            signature_path = temp_path / signature_name
            archive_path.write_bytes(archive_data)
            signature_path.write_bytes(signature_data)
            verify_signature(gpg_home, signature_path, archive_path)
            verify_embedded_checksums(archive_data, platform)
            hashes[arch] = digest

    spec = update_hashes(spec, hashes["x86_64"], hashes["aarch64"])
    spec = replace_once(
        spec,
        r"^(Version:\s+)\S+$",
        rf"\g<1>{version}",
        "spec Version",
    )
    spec = replace_once(
        spec,
        r"^(Release:\s+)\S+$",
        r"\g<1>1%{?dist}",
        "spec Release",
    )
    makefile = replace_once(
        makefile,
        r"^(version := )\S+$",
        rf"\g<1>{version}",
        "COPR Makefile version",
    )

    date = datetime.now(timezone.utc).strftime("%a %b %d %Y")
    changelog = (
        f"* {date} AWS Credential Daemon COPR <noreply@github.com> - {version}-1\n"
        f"- Update AWS Credential Daemon to {version}\n"
        "- Refresh signed TPM archive checksums for x86_64 and aarch64\n\n"
    )
    spec = replace_once(
        spec,
        r"^%changelog[ \t]*\n",
        "%changelog\n" + changelog,
        "spec changelog",
    )

    # Write only after every asset has passed signature and checksum validation.
    spec_path.write_text(spec)
    makefile_path.write_text(makefile)

    print("updated=true")
    print(f"version={version}")
    print(f"release_url={release.get('html_url', '')}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:  # fail closed so no partial update PR is made
        print(f"Release update failed: {error}", file=sys.stderr)
        sys.exit(1)
