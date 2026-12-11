import json
import os
from pathlib import Path
import runpy
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


REPO = Path(__file__).resolve().parents[1]


@unittest.skipUnless(
    all(shutil.which(name) for name in ("ansible-vault", "ansible-playbook"))
    and (shutil.which("openssl") or any(Path("/nix/store").glob("*-openssl-*-bin/bin/openssl"))),
    "OpenSSL and Ansible are required",
)
class ConfigurationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = tempfile.TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        cls.secret_dir = Path(scratch.name) / "secrets"
        cls.env = {
            **os.environ,
            "LAB8_SECRETS_DIR": str(cls.secret_dir),
            "ANSIBLE_LOCAL_TEMP": str(Path(scratch.name) / "ansible"),
        }
        cls.run_command(sys.executable, "scripts/init-secrets.py", "--ensure")
        cls.env["ANSIBLE_VAULT_PASSWORD_FILE"] = str(cls.secret_dir / "vault-password")
        cls.vault_option = (
            "--vault-password-file", str(cls.secret_dir / "vault-password")
        )

    @classmethod
    def run_command(cls, *command, check=True):
        return subprocess.run(
            command, cwd=REPO, env=cls.env, check=check, capture_output=True, text=True
        )

    def test_syntax_for_provisioning_and_verification(self):
        for playbook in ("site.yml", "molecule/ejabberd/converge.yml", "molecule/ejabberd/verify.yml"):
            with self.subTest(playbook=playbook):
                result = self.run_command(
                    "ansible-playbook", playbook, "--syntax-check"
                )
                self.assertNotIn("skipping vars_files", result.stderr)

    @unittest.skipUnless(shutil.which("ansible-lint"), "ansible-lint is required")
    def test_ansible_lint_with_encrypted_vars(self):
        result = self.run_command("ansible-lint", "--offline", "--project-dir", str(REPO), check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_initialization_keeps_vault_private_and_preserves_existing_secrets(self):
        before = {path.name: path.read_bytes() for path in self.secret_dir.iterdir()}
        self.assertEqual(set(before), {"vault.yml", "vault-password", "lab-ca.crt"})
        self.assertTrue(before["vault.yml"].startswith(b"$ANSIBLE_VAULT;"))
        self.assertEqual(stat.S_IMODE(self.secret_dir.stat().st_mode), 0o700)
        for path in self.secret_dir.iterdir():
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        result = self.run_command(sys.executable, "scripts/init-secrets.py", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.run_command(sys.executable, "scripts/init-secrets.py", "--ensure")
        self.assertEqual(before, {path.name: path.read_bytes() for path in self.secret_dir.iterdir()})

        result = self.run_command(
            "ansible-vault", "view", *self.vault_option, str(self.secret_dir / "vault.yml")
        )
        self.assertEqual(set(json.loads(result.stdout)["vault_xmpp_passwords"]), {"alice", "bob"})

    def test_incomplete_vault_is_reported_without_replacing_files(self):
        with tempfile.TemporaryDirectory() as partial_dir:
            password_file = Path(partial_dir) / "vault-password"
            password_file.write_text("test-only\n")
            result = subprocess.run(
                [sys.executable, "scripts/init-secrets.py", "--ensure"], cwd=REPO,
                env={**self.env, "LAB8_SECRETS_DIR": partial_dir},
                capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Incomplete Vault", result.stderr)
            self.assertEqual(password_file.read_text(), "test-only\n")
            self.assertEqual(list(Path(partial_dir).iterdir()), [password_file])


class OpenSSLTests(unittest.TestCase):
    def test_nix_openssl_is_found_without_a_path_entry(self):
        helpers = runpy.run_path(str(REPO / "scripts/init-secrets.py"))
        with tempfile.TemporaryDirectory() as scratch:
            openssl = Path(scratch) / "openssl"
            openssl.touch(mode=0o700)
            with (
                patch.dict(os.environ, {"PATH": scratch + "/empty"}, clear=True),
                patch.object(Path, "glob", return_value=iter([openssl])) as search,
            ):
                self.assertEqual(helpers["find_openssl"](), str(openssl))
                search.assert_called_once_with("*-openssl-*-bin/bin/openssl")
