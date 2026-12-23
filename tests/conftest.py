"""Fixtures for the tests that need a whole document.

By default they run on the synthetic files of `synthetic.py`, so they run in
CI. Set HWPKIT_FIXTURE or HWPKIT_HWPX_FIXTURE to run them on a file of your
own instead. Never commit a real document.
"""

from __future__ import annotations

import os

import pytest

import synthetic


@pytest.fixture
def hwp_fixture(tmp_path_factory):
    path = os.environ.get("HWPKIT_FIXTURE")
    return path or synthetic.build_hwp(tmp_path_factory.mktemp("synthetic") / "synthetic.hwp")


@pytest.fixture
def hwpx_fixture(tmp_path_factory):
    pytest.importorskip("lxml")
    path = os.environ.get("HWPKIT_HWPX_FIXTURE")
    return path or synthetic.build_hwpx(tmp_path_factory.mktemp("synthetic") / "synthetic.hwpx")
