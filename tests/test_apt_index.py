import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[1]
MOCK_APT = """
import os
from pathlib import Path
import sys

state = Path(os.environ["LAB_TEST_APT_STATE"])
if Path(sys.argv[0]).name == "apt-get":
    assert sys.argv[1:] == ["--error-on=any", "-o", "Acquire::Retries=3", "update"]
    state.touch()
    state.with_suffix(".updated").touch()
else:
    assert sys.argv[1:] == ["--no-all-versions", "show", "nftables"]
    if not state.exists():
        sys.exit(100)
    print("Package: nftables\\nVersion: 1.1.3-1")
"""


class AptIndexTests(unittest.TestCase):
    def test_missing_candidate_is_refreshed_but_healthy_index_is_reused(self):
        for candidate_exists in (False, True):
            with self.subTest(candidate_exists=candidate_exists), tempfile.TemporaryDirectory() as scratch:
                work = Path(scratch)
                state = work / "nftables-index"
                if candidate_exists:
                    state.touch()
                for name in ("apt-cache", "apt-get"):
                    executable = work / name
                    executable.write_text(f"#!{sys.executable}\n" + MOCK_APT)
                    executable.chmod(0o700)

                result = subprocess.run(
                    ["/bin/sh", str(REPO / "roles/common/files/ensure-apt-index.sh")],
                    cwd=REPO,
                    env={
                        **os.environ,
                        "PATH": f"{work}:{os.environ['PATH']}",
                        "LAB_TEST_APT_STATE": str(state),
                    },
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertTrue(state.exists())
                self.assertEqual(state.with_suffix(".updated").exists(), not candidate_exists)
