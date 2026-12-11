import base64
import hmac
from pathlib import Path
import re
import runpy
import sqlite3
import unittest
from unittest.mock import patch


REPO = Path(__file__).resolve().parents[1]
FILTERS = runpy.run_path(str(REPO / "filter_plugins/ejabberd_registration.py"))
SCRAM = FILTERS["FilterModule"]().filters()["ejabberd_scram"]


class EjabberdRegistrationTests(unittest.TestCase):
    def test_scram_fields_can_verify_the_rfc_5802_exchange(self):
        salt = base64.b64decode("QSXCR+Q6sek8bf92")
        with patch("secrets.token_bytes", return_value=salt):
            credentials = SCRAM("pencil")
        auth_message = (
            b"n=user,r=fyko+d2lbbFgONRv9qkxdawL,"
            b"r=fyko+d2lbbFgONRv9qkxdawL3rfcNHYJY1ZVvWVs7j,s=QSXCR+Q6sek8bf92,i=4096,"
            b"c=biws,r=fyko+d2lbbFgONRv9qkxdawL3rfcNHYJY1ZVvWVs7j"
        )
        signature = hmac.digest(base64.b64decode(credentials["server_key"]), auth_message, "sha1")
        self.assertEqual(base64.b64encode(signature), b"rmF9pqV8S7suAoZWja4dJRkFsKQ=")
        self.assertEqual(credentials["iterations"], 4096)

    def test_registration_adds_new_accounts_without_overwriting_existing_credentials(self):
        raw_query = (REPO / "roles/ejabberd/files/ensure-xmpp-account.sql").read_text()
        query = re.sub(r"%\((\w+)\)s", r":\1", raw_query)
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("ATTACH DATABASE ':memory:' AS public")
        db.execute(
            "CREATE TABLE public.users (username text PRIMARY KEY, password text NOT NULL, "
            "serverkey text NOT NULL, salt text NOT NULL, iterationcount integer NOT NULL)"
        )
        original = {"username": "alice", **SCRAM("initial-password")}
        replacement = {"username": "alice", **SCRAM("different-password")}
        new_user = {"username": "bob", **SCRAM("second-account")}

        self.assertEqual(db.execute(query, original).rowcount, 1)
        self.assertEqual(db.execute(query, replacement).rowcount, 0)
        self.assertEqual(db.execute(query, new_user).rowcount, 1)
        self.assertEqual(db.execute(
            "SELECT username, password FROM public.users ORDER BY username"
        ).fetchall(), [("alice", original["stored_key"]), ("bob", new_user["stored_key"])])
