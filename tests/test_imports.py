#    Copyright 2026 Genesis Corporation.
#
#    Licensed under the Apache License, Version 2.0 (the "License"); you may
#    not use this file except in compliance with the License. You may obtain
#    a copy of the License at
#
#         http://www.apache.org/licenses/LICENSE-2.0
#
#    Unless required by applicable law or agreed to in writing, software
#    distributed under the License is distributed on an "AS IS" BASIS, WITHOUT
#    WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied. See the
#    License for the specific language governing permissions and limitations
#    under the License.

import pathlib
import subprocess
import sys
import tempfile
import unittest


class ModuleImportTests(unittest.TestCase):
    def test_module_imports_are_resolved_without_executing_package_code(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            package = root / "example_imports"
            namespace = package / "nested"
            namespace.mkdir(parents=True)
            initialized = root / "initialized"
            (package / "__init__.py").write_text(
                f"from pathlib import Path\nPath({str(initialized)!r}).touch()\n",
                encoding="utf-8",
            )
            (namespace / "helpers.py").write_text("VALUE = 1\n", encoding="utf-8")
            (namespace / "facade.py").write_text(
                "from . import helpers as public_module\n", encoding="utf-8"
            )
            source = namespace / "consumer.py"
            source.write_text(
                "from __future__ import annotations\n"
                "from . import helpers\n"
                "from .facade import public_module\n"
                "from .helpers import (\n"
                "    VALUE as value,\n"
                ")\n"
                "from urllib import parse\n"
                "from urllib.parse import urlparse\n"
                "from os import path\n"
                "from collections import abc\n"
                "from types import SimpleNamespace\n"
                "from absent_optional_package import Client\n",
                encoding="utf-8",
            )

            path = str(source.relative_to(root))
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "flake8",
                    "--isolated",
                    "--select",
                    "H302",
                    path,
                ],
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
            )

            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(
                result.stdout.splitlines(),
                [
                    f"{path}:5:5: H302 Import modules only (from .helpers import VALUE)",
                    f"{path}:8:26: H302 Import modules only (from urllib.parse import urlparse)",
                    f"{path}:11:19: H302 Import modules only (from types import SimpleNamespace)",
                ],
            )
            self.assertFalse(initialized.exists())
