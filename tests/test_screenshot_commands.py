import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[2]
ZSH = shutil.which("zsh")


@unittest.skipUnless(ZSH, "zsh is required")
class ScreenshotCommandsTests(unittest.TestCase):
    def test_molecule_step_works_without_molecule_or_report_dir_in_the_environment(self):
        instructions = (REPO / "ЛР8 — скриншоты для отчёта.md").read_text()
        section = instructions.split("## 03.", 1)[1].split("## 04.", 1)[0]
        block = next(
            block for block in re.findall(r"```bash\n(.*?)\n```", section, re.S)
            if "--command molecule" in block
        )
        with tempfile.TemporaryDirectory() as scratch:
            workspace = Path(scratch)
            bin_dir = workspace / "bin"
            bin_dir.mkdir()
            for name in ("mkdir", "tee"):
                (bin_dir / name).symlink_to(shutil.which(name))
            nix = bin_dir / "nix"
            nix.write_text(
                '#!/bin/sh\n'
                'test "$4" = "nixpkgs#molecule" && test "$5" = "nixpkgs#openssl" &&\n'
                'test "$LAB8_SECRETS_DIR" = "$HOME/.config/lab8-xmpp" &&\n'
                'printf "Molecule via Nix\\n"\n'
            )
            nix.chmod(0o700)

            result = subprocess.run(
                [ZSH, "-fc", 'export PATH="$LAB_TEST_BIN"\nunset LAB8_REPORT_DIR LAB8_SECRETS_DIR\n' + block],
                cwd=workspace,
                env={"LAB_TEST_BIN": str(bin_dir), "HOME": os.environ["HOME"]},
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            logfile = workspace / ".ansible/report/03-molecule.log"
            self.assertEqual(logfile.read_text(), "Molecule via Nix\n")

    def test_lint_step_works_in_a_new_zsh_without_ansible_lint(self):
        instructions = (REPO / "ЛР8 — скриншоты для отчёта.md").read_text()
        section = instructions.split("## 02.", 1)[1].split("## 03.", 1)[0]
        block = re.search(r"```bash\n(.*?)\n```", section, re.S).group(1)
        with tempfile.TemporaryDirectory() as scratch:
            workspace = Path(scratch)
            bin_dir = workspace / "bin"
            bin_dir.mkdir()
            for name in ("mkdir", "tee"):
                (bin_dir / name).symlink_to(shutil.which(name))
            nix = bin_dir / "nix"
            nix.write_text(
                '#!/bin/sh\n'
                'test "$4" = "nixpkgs#ansible-lint" &&\n'
                'test "$7" = "--project-dir" && test "$8" = "$PWD" &&\n'
                'test "$ANSIBLE_VAULT_PASSWORD_FILE" = "$HOME/.config/lab8-xmpp/vault-password" &&\n'
                'printf "Lint via Nix\\n"\n'
            )
            nix.chmod(0o700)

            block = block.replace("/home/dev/Projects/CN/Lab8_1/stand", str(workspace), 1)
            result = subprocess.run(
                [ZSH, "-fc", 'export PATH="$LAB_TEST_BIN"\nunset LAB8_REPORT_DIR LAB8_SECRETS_DIR\n' + block],
                env={"LAB_TEST_BIN": str(bin_dir), "HOME": os.environ["HOME"]},
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            logfile = workspace / ".ansible/report/02-ansible-lint.log"
            self.assertEqual(logfile.read_text(), "Lint via Nix\n")
