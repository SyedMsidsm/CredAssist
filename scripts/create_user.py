"""Makes a real account. There is no public sign-up.

  python scripts/create_user.py email role "Name" [--space ID]
"""
import argparse
import getpass
import os

from server import auth
from server.db import Db

parser = argparse.ArgumentParser()
parser.add_argument("email")
parser.add_argument("role", choices=["member", "staff"])
parser.add_argument("name")
parser.add_argument("--space", type=int, help="join an existing space instead of making one")
args = parser.parse_args()

password = getpass.getpass("Password (8 characters or more): ")
if len(password) < 8:
    raise SystemExit("Too short.")
db = Db(os.environ["DATABASE_URL"])
space = args.space or db.new_space(is_demo=False)
db.new_user(space, args.role, args.name, args.email.strip().lower(), auth.hash_password(password))
print(f"Made {args.role} {args.email} in space {space}.")
db.close()
