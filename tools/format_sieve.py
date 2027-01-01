# /// script
# requires-python = ">=3.11"
# dependencies = ["fastmail-sieve==0.7.0"]
# ///
"""Format local files and check syntax with Fastmail's extensions."""

import argparse
from pathlib import Path

from fastmail_sieve.sieve.format import format_files
from fastmail_sieve.sieve.lint import check_file
from render_sieve import sections

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs="*")
    parser.add_argument("--check-render", action="store_true")
    args = parser.parse_args()

    if args.check_render:
        for name, text in zip(("middle", "bottom"), sections(), strict=True):
            if error := check_file(name, text):
                parser.error(error)
    else:
        format_files(args.paths)

        for path in args.paths:
            if error := check_file(path.name, path.read_text()):
                parser.error(error)
