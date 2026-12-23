# Test fixtures

`tests/synthetic.py` generates compressed and uncompressed `.hwp` files and a `.hwpx` file, each with two sections, a 2 × 2 table, an empty cell, a checkbox, and filler text. Nothing is copied from a real document, and no `.hwp` or `.hwpx` files are committed. The generator uses its own compound-file writer so the tests do not depend on hwpkit to write their `.hwp` inputs.

To run the 8 fixture tests on your own document instead, set `HWPKIT_FIXTURE` to a `.hwp` file or `HWPKIT_HWPX_FIXTURE` to a `.hwpx` file.
