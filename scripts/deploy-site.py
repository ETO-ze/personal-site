#!/usr/bin/env python3
"""Safely deploy the DuskRain static entry pages over SSH.

Credentials are read from environment variables and are never stored here.
The script backs up every replaced file, uploads to temporary names, verifies
hashes, and moves the root HTML last so visitors never see missing assets.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import posixpath
import shlex
import sys
import time
from pathlib import Path

import paramiko


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SITE_ROOT = PROJECT_ROOT / "site"
REMOTE_ROOT = "/www/wwwroot/duskrain.cn/landing"
REMOTE_BACKUPS = "/www/wwwroot/duskrain.cn/backups"

PRIMARY_DEPLOY_FILES = (
    "auth/auth.css",
    "auth/session.js",
    "account/index.html",
    "personal/personal.css",
    "personal/personal.js",
    "personal/index.html",
    "index.html",
)

REQUIRED_REMOTE_FILES = (
    "assets/site-icon.png",
    "assets/favicon.ico",
    "styles.css",
    "personal/assets/duskrain-planet-horizon-4k.avif",
    "personal/assets/duskrain-planet-horizon-mobile.avif",
)


def collect_rain_core_files() -> tuple[str, ...]:
    """Return the generated test-route files without touching existing routes."""
    rain_core_root = SITE_ROOT / "rain-core"
    if not rain_core_root.is_dir():
        raise SystemExit(f"Missing generated test route: {rain_core_root}")

    files = tuple(
        sorted(
            path.relative_to(SITE_ROOT).as_posix()
            for path in rain_core_root.rglob("*")
            if path.is_file()
        )
    )
    if not files:
        raise SystemExit(f"No files found for generated test route: {rain_core_root}")
    return files


def collect_rain_core_v4_files() -> tuple[str, ...]:
    """Return only the isolated V4 route, preserving every earlier version."""
    v4_root = SITE_ROOT / "rain-core" / "v4"
    if not v4_root.is_dir():
        raise SystemExit(f"Missing generated V4 test route: {v4_root}")

    files = tuple(
        sorted(
            path.relative_to(SITE_ROOT).as_posix()
            for path in v4_root.rglob("*")
            if path.is_file()
        )
    )
    if not files:
        raise SystemExit(f"No files found for generated V4 test route: {v4_root}")
    return files


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", required=True)
    parser.add_argument("--port", type=int, default=22)
    parser.add_argument("--user", default="root")
    parser.add_argument("--deploy", action="store_true")
    parser.add_argument(
        "--rain-core",
        action="store_true",
        help="Deploy only the generated /rain-core/ test route.",
    )
    parser.add_argument(
        "--rain-core-v4",
        action="store_true",
        help="Deploy only the generated /rain-core/v4/ route.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    password = os.environ.get("DUSKRAIN_SSH_PASSWORD")

    if args.rain_core and args.rain_core_v4:
        raise SystemExit("Choose either --rain-core or --rain-core-v4, not both.")
    deploy_files = (
        collect_rain_core_v4_files()
        if args.rain_core_v4
        else collect_rain_core_files()
        if args.rain_core
        else PRIMARY_DEPLOY_FILES
    )
    local_files = {relative: SITE_ROOT / relative for relative in deploy_files}
    missing_local = [str(path) for path in local_files.values() if not path.is_file()]
    if missing_local:
        raise SystemExit("Missing local deployment files: " + ", ".join(missing_local))

    client = paramiko.SSHClient()
    client.load_system_host_keys()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(
        hostname=args.host,
        port=args.port,
        username=args.user,
        password=password,
        allow_agent=True,
        look_for_keys=True,
        timeout=20,
        banner_timeout=20,
        auth_timeout=20,
    )

    def run(command: str) -> str:
        _, stdout, stderr = client.exec_command(command, timeout=45)
        output = stdout.read().decode("utf-8", "replace")
        error = stderr.read().decode("utf-8", "replace")
        status = stdout.channel.recv_exit_status()
        if status:
            raise RuntimeError(f"Remote command failed ({status}): {error.strip()}")
        return output.strip()

    try:
        print(run("hostname; test -d " + shlex.quote(REMOTE_ROOT) + "; printf 'remote-root-ok'"))
        sftp = client.open_sftp()
        try:
            if args.rain_core_v4:
                print("Preflight OK: /rain-core/v4/ is isolated from V2/V3 and root routes.")
            elif args.rain_core:
                print("Preflight OK: /rain-core/ is isolated from existing routes.")
            else:
                missing_remote = []
                for relative in REQUIRED_REMOTE_FILES:
                    remote = posixpath.join(REMOTE_ROOT, relative)
                    try:
                        sftp.stat(remote)
                    except FileNotFoundError:
                        missing_remote.append(remote)
                if missing_remote:
                    raise RuntimeError("Required remote assets are missing: " + ", ".join(missing_remote))
                print("Preflight OK: required shared assets exist.")
            if not args.deploy:
                print("Plan only; pass --deploy to apply the release.")
                return 0

            stamp = time.strftime("%Y%m%d%H%M%S")
            release_name = "rain-core-v4" if args.rain_core_v4 else "rain-core" if args.rain_core else "site-root-swap"
            backup_root = posixpath.join(REMOTE_BACKUPS, f"{release_name}-{stamp}")
            run("install -d -m 0755 " + shlex.quote(backup_root))

            existed: dict[str, bool] = {}
            for relative in deploy_files:
                remote = posixpath.join(REMOTE_ROOT, relative)
                backup = posixpath.join(backup_root, relative)
                try:
                    sftp.stat(remote)
                    existed[relative] = True
                    run(
                        "install -d -m 0755 "
                        + shlex.quote(posixpath.dirname(backup))
                        + " && cp -a -- "
                        + shlex.quote(remote)
                        + " "
                        + shlex.quote(backup)
                    )
                except FileNotFoundError:
                    existed[relative] = False

            uploaded: list[tuple[str, str]] = []
            for relative, local in local_files.items():
                remote = posixpath.join(REMOTE_ROOT, relative)
                temporary = remote + f".codex-new-{stamp}"
                run("install -d -m 0755 " + shlex.quote(posixpath.dirname(remote)))
                sftp.put(str(local), temporary)
                sftp.chmod(temporary, 0o644)
                remote_hash = run("sha256sum " + shlex.quote(temporary) + " | cut -d' ' -f1")
                if remote_hash.lower() != sha256(local):
                    raise RuntimeError(f"Hash mismatch after upload: {relative}")
                uploaded.append((relative, temporary))

            try:
                for relative, temporary in uploaded:
                    remote = posixpath.join(REMOTE_ROOT, relative)
                    run("mv -f -- " + shlex.quote(temporary) + " " + shlex.quote(remote))

                run(
                    "if command -v nginx >/dev/null 2>&1; then nginx -t; "
                    "elif test -x /www/server/nginx/sbin/nginx; then /www/server/nginx/sbin/nginx -t; "
                    "else printf 'nginx-test-command-not-found'; fi"
                )
                if args.rain_core_v4:
                    v4_title = run(
                        "grep -F '<title>DuskRain — Rain Core V4</title>' "
                        + shlex.quote(posixpath.join(REMOTE_ROOT, "rain-core/v4/index.html"))
                    )
                    v4_og = run(
                        "test -s "
                        + shlex.quote(posixpath.join(REMOTE_ROOT, "rain-core/v4/assets/v4/og-rain-core-v4.png"))
                        + " && printf 'v4-og-ok'"
                    )
                    if not v4_title or not v4_og:
                        raise RuntimeError("Remote /rain-core/v4/ verification failed")
                elif args.rain_core:
                    test_route = run(
                        "grep -F '<title>Rain Core / Boundary Study 01</title>' "
                        + shlex.quote(posixpath.join(REMOTE_ROOT, "rain-core/index.html"))
                    )
                    spatial_preview = run(
                        "grep -F '<title>Rain Core / Spatial Assembly V2</title>' "
                        + shlex.quote(posixpath.join(REMOTE_ROOT, "rain-core/v2/index.html"))
                    )
                    v3_skeleton_review = run(
                        "grep -F '<title>Rain Core / V3 Assembly</title>' "
                        + shlex.quote(posixpath.join(REMOTE_ROOT, "rain-core/v3/index.html"))
                    )
                    v3_model = run(
                        "test -s "
                        + shlex.quote(posixpath.join(REMOTE_ROOT, "rain-core/assets/v3/rain_core_v3_complete.glb"))
                        + " && printf 'v3-model-ok'"
                    )
                    v3_assembly1_model = run(
                        "test -s "
                        + shlex.quote(posixpath.join(REMOTE_ROOT, "rain-core/assets/v3/rain_core_v3_assembly1.glb"))
                        + " && printf 'v3-assembly1-model-ok'"
                    )
                    if not test_route or not spatial_preview or not v3_skeleton_review or not v3_model or not v3_assembly1_model:
                        raise RuntimeError("Remote /rain-core/ verification failed")
                else:
                    root_title = run(
                        "grep -F '<title>DuskRain 个人官网</title>' "
                        + shlex.quote(posixpath.join(REMOTE_ROOT, "index.html"))
                    )
                    system_title = run(
                        "grep -F '<title>DuskRain Control Nexus</title>' "
                        + shlex.quote(posixpath.join(REMOTE_ROOT, "personal/index.html"))
                    )
                    if not root_title or not system_title:
                        raise RuntimeError("Remote route verification failed")
            except Exception:
                for relative in deploy_files:
                    remote = posixpath.join(REMOTE_ROOT, relative)
                    backup = posixpath.join(backup_root, relative)
                    if existed[relative]:
                        run("cp -a -- " + shlex.quote(backup) + " " + shlex.quote(remote))
                    else:
                        run("rm -f -- " + shlex.quote(remote))
                raise

            print(f"DEPLOY_OK backup={backup_root}")
            return 0
        finally:
            sftp.close()
    finally:
        client.close()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"DEPLOY_FAILED: {error}", file=sys.stderr)
        raise SystemExit(1)
