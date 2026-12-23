"""The documented API and the public API must not drift apart.

`docs/api.md` documents every public name, and nothing the docs, the README or
`llms.txt` / `llms-full.txt` mention may be missing from the package.
"""

from __future__ import annotations

import importlib
import inspect
import re
from pathlib import Path

import pytest

import hwpkit

pytest.importorskip("lxml")     # the .hwpx names resolve only with it installed

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
if not (DOCS / "api.md").exists():      # the sdist ships the tests, not the docs
    pytest.skip("needs the repository's docs/", allow_module_level=True)
PAGES = [ROOT / "README.md", *sorted(DOCS.rglob("*.md")), DOCS / "llms.txt", DOCS / "llms-full.txt"]
#: `hwpkit.` strings in the docs that are file or host names, not Python
NOT_PYTHON = ("hwpkit.ebenworks", "hwpkit.css")


def _read(path):
    return path.read_text(encoding="utf-8")


def _resolve(dotted):
    """The object `dotted` names, importing as far as there are modules."""
    parts = dotted.split(".")
    found = importlib.import_module(parts[0])
    for i, part in enumerate(parts[1:], start=2):
        if not hasattr(found, part):
            importlib.import_module(".".join(parts[:i]))
        found = getattr(found, part)
    return found


def _missing(dotted):
    try:
        _resolve(dotted)
    except (ImportError, AttributeError):
        return True
    return False


#: one import statement: names in brackets may run over lines, others may not
IMPORT = re.compile(
    r"\bfrom (hwpkit(?:\.\w+)*) import[ \t]*"
    r"(?:\(([^)]*)\)"
    r"|(\w+(?:[ \t]+as[ \t]+\w+)?(?:[ \t]*,[ \t]*\w+(?:[ \t]+as[ \t]+\w+)?)*))")


def _imported(text):
    """Every `module.name` that an import statement in `text` asks hwpkit for."""
    found = set()
    for module, bracketed, plain in IMPORT.findall(text):
        for part in (bracketed or plain).split(","):
            words = part.split()
            if words and words[0].isidentifier():
                found.add(f"{module}.{words[0]}")
    return found


def _called_through_modules(text):
    """`module.name` for calls and constants reached through an imported
    hwpkit module, as in `cs.find_charshape(...)` or `R.TAG_PARA_TEXT`."""
    used = set()
    for module, bracketed, plain in IMPORT.findall(text):
        for part in (bracketed or plain).split(","):
            words = part.split()
            if not words or not words[0].isidentifier():
                continue
            dotted, alias = f"{module}.{words[0]}", words[0]
            if len(words) > 2 and words[1] == "as":
                alias = words[2]
            if not inspect.ismodule(None if _missing(dotted) else _resolve(dotted)):
                continue
            for name in re.findall(rf"(?<![\w.]){alias}\.([A-Za-z_]\w*)\s*\(", text):
                used.add(f"{dotted}.{name}")
            for name in re.findall(rf"(?<![\w.]){alias}\.([A-Z][A-Z0-9_]+)\b", text):
                used.add(f"{dotted}.{name}")
    return used


def test_every_import_statement_is_read():
    text = ("from hwpkit import cfb, records\nfrom hwpkit.pipeline import docinfo_sid as d\n"
            "from hwpkit import (load,\n    dump)\nfrom hwpkit.hwpx import HwpxFile doc = f(a, b)")
    assert _imported(text) == {
        "hwpkit.cfb", "hwpkit.records", "hwpkit.pipeline.docinfo_sid",
        "hwpkit.load", "hwpkit.dump", "hwpkit.hwpx.HwpxFile"}


def _public_methods(cls):
    return {name: member for name, member in inspect.getmembers(cls)
            if callable(member) and (not name.startswith("_") or name == "__len__")
            and name not in dir(object)}


def test_every_public_name_is_in_the_api_reference():
    page = _read(DOCS / "api.md")
    directives = re.findall(r"^::: (\S+)", page, flags=re.M)
    documented = [_resolve(d) for d in directives]
    missing = []
    for name in hwpkit.__all__:
        value = getattr(hwpkit, name)
        if callable(value):
            if not any(value is d for d in documented):
                missing.append(name)
        elif name != "__version__" and f"`{name}`" not in page:        # a constant
            missing.append(name)
    assert not missing, f"add to docs/api.md: {missing}"


def test_every_api_reference_entry_is_public_exists_and_has_a_docstring():
    for directive in re.findall(r"^::: (\S+)", _read(DOCS / "api.md"), flags=re.M):
        assert not any(part.startswith("_") for part in directive.split(".")), directive
        assert not _missing(directive), f"docs/api.md names {directive}, which does not exist"
        assert inspect.getdoc(_resolve(directive)), f"{directive} has no docstring"


@pytest.mark.parametrize("cls", (hwpkit.HwpFile, hwpkit.HwpxFile), ids=lambda c: c.__name__)
def test_every_public_method_is_shown_in_the_api_reference(cls):
    """The reference page lists a method only when it has a docstring."""
    bare = [name for name, member in _public_methods(cls).items()
            if name != "__len__" and not (member.__doc__ or "").strip()]
    assert not bare, f"{cls.__name__} methods without a docstring: {bare}"


def _llms_api_section():
    """The API reference as `llms.txt`, the file coding agents read, has it."""
    parts = _read(DOCS / "llms.txt").split("\n## API reference\n", 1)
    assert len(parts) == 2, "llms.txt has no API reference section"
    return parts[1].split("\n## ", 1)[0]


@pytest.mark.parametrize("cls", (hwpkit.HwpFile, hwpkit.HwpxFile), ids=lambda c: c.__name__)
def test_llms_txt_lists_every_public_method(cls):
    """Its generator can cut a page short, which once dropped a whole editor."""
    heading = f"\n### {cls.__module__}.{cls.__name__} ¶\n"
    section = _llms_api_section()
    assert heading in section, f"llms.txt has no {cls.__name__} in its API reference"
    # up to the next class or group heading; method headings are lower case
    own = re.split(r"\n### (?:hwpkit\.|[A-Z])", section.split(heading, 1)[1])[0]
    missing = [name for name in _public_methods(cls)
               if name != "__len__" and not re.search(rf"^{name} \(", own, re.M)]
    assert not missing, f"llms.txt is missing {cls.__name__} methods: {missing}"


def test_llms_txt_lists_every_public_function_and_class():
    section = _llms_api_section()
    missing = [name for name in hwpkit.__all__
               if callable(getattr(hwpkit, name))
               and not re.search(rf"^### hwpkit\.(?:\w+\.)*{name} ¶$", section, re.M)]
    assert not missing, f"llms.txt is missing from its API reference: {missing}"


@pytest.mark.parametrize("path", PAGES, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_names_used_in_the_docs_exist(path):
    text = _read(path)
    used = {name for name in re.findall(r"\bhwpkit(?:\.[A-Za-z_]\w*)+", text)
            if not name.startswith(NOT_PYTHON)}
    used |= _imported(text) | _called_through_modules(text)
    gone = sorted(name for name in used if _missing(name))
    assert not gone, f"{path.name} mentions {gone}"

    methods = set(re.findall(r"\bdoc\s?\.\s?(\w+)\s?\(", text))
    for cls in (hwpkit.HwpFile, hwpkit.HwpxFile):
        assert methods <= set(_public_methods(cls)), f"{path.name}: not a method of {cls.__name__}"


def _parameters(method):
    """What a caller depends on: each parameter's name, kind and default."""
    return [(p.name, p.kind, p.default) for p in inspect.signature(method).parameters.values()]


def test_both_editors_have_the_same_methods_and_parameters():
    hwp, hwpx = _public_methods(hwpkit.HwpFile), _public_methods(hwpkit.HwpxFile)
    assert set(hwp) == set(hwpx)
    for name in hwp:
        expected, actual = _parameters(hwp[name]), _parameters(hwpx[name])
        if name == "place_image":
            # The two editors have named this parameter differently since 1.0.
            # Callers pass either by name, so neither name may change.
            assert (expected[1][0], actual[1][0]) == ("index", "paragraph_index")
            actual[1] = ("index", *actual[1][1:])
        assert actual == expected, name


def test_command_line_tools_in_the_docs_are_installed():
    scripts = set(re.findall(r"^(hwpkit-[a-z]+) *=", _read(ROOT / "pyproject.toml"), flags=re.M))
    assert scripts
    for path in PAGES:
        named = set(re.findall(r"(?<![\w/.-])(hwpkit-[a-z]+)(?![\w/.-])", _read(path)))
        assert named <= scripts, f"{path.name} names {named - scripts}"
