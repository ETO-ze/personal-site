#!/usr/bin/env python3
from __future__ import annotations

import argparse
import getpass
import sqlite3

from auth_core import AuthError, AuthService, Config


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Manage the DuskRain account database.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("init-db", help="Create or migrate the database schema.")

    create = subparsers.add_parser("create-user", help="Create a verified local user.")
    create.add_argument("--email", required=True)
    create.add_argument("--display-name", required=True)
    create.add_argument(
        "--role",
        choices=("member", "moderator", "owner"),
        default="member",
    )

    subparsers.add_parser("list-users", help="List users without password or token data.")
    subparsers.add_parser("seed-backers", help="Add the initial public backer examples once.")

    status = subparsers.add_parser("set-status", help="Activate or disable a user.")
    status.add_argument("--email", required=True)
    status.add_argument("--status", choices=("active", "disabled"), required=True)

    role = subparsers.add_parser("set-role", help="Assign a member, moderator, or owner role.")
    role.add_argument("--email", required=True)
    role.add_argument("--role", choices=("member", "moderator", "owner"), required=True)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    service = AuthService(Config.from_env())

    if args.command == "init-db":
        print(f"initialized={service.config.database_path}")
        return 0

    if args.command == "create-user":
        password = getpass.getpass("Password (15-128 characters): ")
        confirmation = getpass.getpass("Confirm password: ")
        if password != confirmation:
            print("Passwords do not match.")
            return 2
        try:
            public_id = service.create_verified_user(
                email=args.email,
                display_name=args.display_name,
                password=password,
                role=args.role,
            )
        except (AuthError, sqlite3.IntegrityError) as error:
            print(f"Unable to create user: {error}")
            return 2
        print(f"created={public_id}")
        return 0

    if args.command == "list-users":
        with service.database.connect() as connection:
            rows = connection.execute(
                "SELECT public_id, email, display_name, status, role, email_verified_at, created_at, last_login_at FROM users ORDER BY created_at"
            ).fetchall()
        for row in rows:
            print(
                "\t".join(
                    str(row[key] if row[key] is not None else "-")
                    for key in (
                        "public_id",
                        "email",
                        "display_name",
                        "status",
                        "role",
                        "email_verified_at",
                        "created_at",
                        "last_login_at",
                    )
                )
            )
        return 0

    if args.command == "seed-backers":
        inserted = service.seed_backers(
            [
                {"display_name": "吕俊泽", "amount": "1208", "currency": "CNY", "display_order": 10},
                {"display_name": "李昕阳", "amount": "50", "currency": "CNY", "display_order": 20},
                {"display_name": "王钰泽", "amount": "9.9", "currency": "CNY", "display_order": 30},
                {"display_name": "jack pallorr", "amount": "121", "currency": "USD", "display_order": 40},
            ]
        )
        print(f"inserted={inserted}")
        return 0

    if args.command == "set-status":
        email = service.normalize_email(args.email)
        with service.database.connect() as connection:
            cursor = connection.execute(
                "UPDATE users SET status = ?, updated_at = strftime('%s','now') WHERE email = ?",
                (args.status, email),
            )
            if args.status == "disabled":
                connection.execute(
                    "DELETE FROM sessions WHERE user_id IN (SELECT id FROM users WHERE email = ?)",
                    (email,),
                )
        if cursor.rowcount != 1:
            print("User not found.")
            return 2
        print(f"status={args.status}")
        return 0

    if args.command == "set-role":
        email = service.normalize_email(args.email)
        with service.database.connect() as connection:
            cursor = connection.execute(
                "UPDATE users SET role = ?, updated_at = strftime('%s','now') WHERE email = ?",
                (args.role, email),
            )
        if cursor.rowcount != 1:
            print("User not found.")
            return 2
        print(f"role={args.role}")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
