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

"""Flake8 checks shared by Exordos repositories."""

from __future__ import annotations

import ast
import collections.abc
import functools
import pathlib
import sys
import types
from importlib import util

import astroid
from astroid import modutils, nodes


def _package_name(filename: str) -> str:
    try:
        parts = modutils.modpath_from_file(filename)
    except ImportError:
        # A namespace package may have no __init__.py in its path.
        path = pathlib.Path(filename).resolve()
        root = pathlib.Path.cwd()
        if not path.is_relative_to(root):
            return ""
        return ".".join(path.relative_to(root).parts[:-1])
    return ".".join(parts[:-1])


@functools.cache
def _imports_member(source: str, name: str) -> bool:
    try:
        module = astroid.MANAGER.ast_from_module_name(source)
        # A name without a binding can be a submodule or a dynamic export.
        if name not in module.locals:
            return False
        values = tuple(module.igetattr(name))
    except astroid.AstroidError:
        return False

    if any(isinstance(value, nodes.Module) for value in values):
        return False
    if values and all(value is not astroid.Uninferable for value in values):
        return True

    # Resolve stdlib aliases for native types through modules already in memory.
    loaded = sys.modules.get(module.name)
    if module.name in sys.stdlib_module_names and loaded is not None:
        namespace = vars(loaded)
        return (
            namespace.get("__file__") == module.file
            and name in namespace
            and not isinstance(namespace[name], types.ModuleType)
        )
    return False


class ModuleImports:
    """Report direct member imports while allowing submodules and module aliases."""

    def __init__(self, tree: ast.Module, filename: str) -> None:
        self.tree = tree
        self.filename = filename

    def run(
        self,
    ) -> collections.abc.Iterator[tuple[int, int, str, type[ModuleImports]]]:
        for statement in ast.walk(self.tree):
            if not isinstance(statement, ast.ImportFrom):
                continue
            source = "." * statement.level + (statement.module or "")
            if source == "__future__":
                continue
            module_name = source
            if statement.level:
                try:
                    module_name = util.resolve_name(
                        source, _package_name(self.filename)
                    )
                except ImportError:
                    continue
            for alias in statement.names:
                if alias.name == "*" or _imports_member(module_name, alias.name):
                    message = (
                        f"H302 Import modules only (from {source} import {alias.name})"
                    )
                    yield alias.lineno, alias.col_offset, message, type(self)
