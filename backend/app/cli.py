"""Command line: make the first Admin account for team mode.

    .venv/bin/python -m app.cli create-admin <user name>

The password is typed at a prompt (never on the command line, so it stays out of the shell history).
"""

import argparse
import getpass
import sys

from app import auth
from app.store import Store


def main(argv: list[str] | None = None, read_password=getpass.getpass, store: Store | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("create-admin", help="make an Admin account for team mode")
    make.add_argument("username")
    args = parser.parse_args(argv)
    password = read_password("Password: ")
    if password != read_password("Password again: "):
        print("The two passwords differ; nothing was made.", file=sys.stderr)
        return 1
    problem = auth.create_user(store or Store(), args.username, password, "admin")
    if problem:
        print(f"{problem}; nothing was made.", file=sys.stderr)
        return 1
    print(f"Admin account {args.username} made.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
