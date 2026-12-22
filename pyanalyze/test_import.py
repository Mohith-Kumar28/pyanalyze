# static analysis: ignore
import ast
from pathlib import Path
from typing import Any

from .checker import Checker
from .implementation import assert_is_value
from .test_name_check_visitor import (
    ConfiguredNameCheckVisitor,
    TestNameCheckVisitorBase,
)
from .test_node_visitor import assert_passes
from .value import KnownValue


class TestImport(TestNameCheckVisitorBase):
    @assert_passes()
    def test_import(self):
        import pyanalyze as P

        def capybara() -> None:
            import pyanalyze
            import pyanalyze as py
            import pyanalyze.extensions as E

            assert_is_value(pyanalyze, KnownValue(P))
            assert_is_value(py, KnownValue(P))
            assert_is_value(E, KnownValue(P.extensions))

    @assert_passes()
    def test_import_from(self):
        def capybara():
            import pyanalyze as P

            def capybara():
                from pyanalyze import extensions
                from pyanalyze.extensions import assert_error

                assert_is_value(extensions, KnownValue(P.extensions))
                assert_is_value(assert_error, KnownValue(P.extensions.assert_error))

    def test_import_star(self):
        self.assert_passes(
            """
            import pyanalyze as P

            if False:
                from pyanalyze import *

                assert_is_value(extensions, KnownValue(P.extensions))
                not_a_name  # E: undefined_name
            """
        )


class TestDisallowedImport(TestNameCheckVisitorBase):
    @assert_passes()
    def test_top_level(self):
        import getopt  # E: disallowed_import
        import xml.etree.ElementTree  # E: disallowed_import
        from getopt import GetoptError  # E: disallowed_import

        print(getopt, GetoptError, xml)  # shut up flake8

        def capybara():
            import getopt  # E: disallowed_import
            import xml.etree.ElementTree  # E: disallowed_import
            from getopt import GetoptError  # E: disallowed_import

            print(getopt, GetoptError, xml)

    @assert_passes()
    def test_nested(self):
        import email  # ok
        import email.base64mime  # ok
        import email.quoprimime  # E: disallowed_import
        from email.quoprimime import unquote  # E: disallowed_import
        from xml.etree import ElementTree  # E: disallowed_import

        print(email, unquote, ElementTree)

        no_way = email.quoprimime  # E: disallowed_import

        def capybara():
            import email.base64mime  # ok
            import email.quoprimime  # E: disallowed_import
            from email.quoprimime import unquote  # E: disallowed_import
            from xml.etree import ElementTree  # E: disallowed_import

            print(email, unquote, ElementTree)

    @assert_passes()
    def test_import_from(self):
        from email import base64mime, quoprimime  # ok  # E: disallowed_import

        print(quoprimime, base64mime)

        def capybara():
            from email import base64mime, quoprimime  # ok  # E: disallowed_import

            print(quoprimime, base64mime)


def test_ignore_comment_on_failed_import(tmp_path: Path) -> None:
    def check(path: Path) -> list[dict[str, Any]]:
        contents = path.read_text()
        tree = ast.parse(contents.encode("utf-8"), str(path))
        visitor = ConfiguredNameCheckVisitor(
            str(path), contents, tree, fail_after_first=False, checker=Checker()
        )
        return visitor.check()

    # Importing the module fails on the import statement, so an ignore comment
    # on that line has to apply to it.
    ignored = tmp_path / "ignored.py"
    ignored.write_text(
        "from __future__ import annotations\n"
        "\n"
        "import a_module_that_does_not_exist  # static analysis: ignore\n"
    )
    assert check(ignored) == []

    reported = tmp_path / "reported.py"
    reported.write_text(
        "from __future__ import annotations\n"
        "\n"
        "import a_module_that_does_not_exist\n"
    )
    assert [failure["lineno"] for failure in check(reported)] == [3]
