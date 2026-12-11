import json
import os
from pathlib import Path
import shutil
import subprocess
import unittest


REPO = Path(__file__).resolve().parents[1]
VAGRANT_CONFIG = """
require "json"
require "ostruct"

module Vagrant
  def self.configure(_version)
    vm = OpenStruct.new
    def vm.define(_name)
    end
    def vm.synced_folder(*, **)
    end
    yield OpenStruct.new(vm: vm, ssh: OpenStruct.new)
    puts JSON.generate([vm.box, vm.box_url, vm.box_version])
  end
end

load "Vagrantfile"
"""


@unittest.skipUnless(shutil.which("ruby"), "Ruby is required")
class VagrantBoxTests(unittest.TestCase):
    def read_box_config(self, **overrides):
        defaults = {"LAB8_VAGRANT_BOX", "LAB8_VAGRANT_BOX_URL", "LAB8_VAGRANT_BOX_VERSION"}
        env = {key: value for key, value in os.environ.items() if key not in defaults}
        result = subprocess.run(
            ["ruby", "-e", VAGRANT_CONFIG], cwd=REPO, env={**env, **overrides},
            check=True, capture_output=True, text=True,
        )
        return json.loads(result.stdout)

    def test_default_box_uses_its_own_metadata_and_pinned_version(self):
        self.assertEqual(self.read_box_config(), [
            "cloudsoe/debian-13",
            "https://boxes.cloudsoe.com/cloudsoe/debian-13.json",
            "202611.15.0",
        ])

    def test_locally_cached_box_does_not_inherit_the_default_metadata(self):
        self.assertEqual(
            self.read_box_config(LAB8_VAGRANT_BOX="local/debian-13"),
            ["local/debian-13", None, None],
        )
