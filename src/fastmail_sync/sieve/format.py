"""Format and validate the Sieve files passed by prek."""

import argparse
from pathlib import Path

from fastmail_sieve.sieve.format import format_files
from fastmail_sieve.sieve.lint import check_file

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs="+")
    paths = parser.parse_args().paths
    format_files(paths)

    for path in paths:
        if error := check_file(path.name, path.read_text()):
            parser.error(error)
