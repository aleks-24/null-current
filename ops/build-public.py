"""Assemble the landing page and Workshop projects for a static host."""

import argparse
import shutil
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New output directory")
    output = parser.parse_args().output
    apps = Path(__file__).resolve().parents[1] / "apps"
    landing = apps / "landing"
    workshop = apps / "workshop"

    if output.exists():
        parser.error("output already exists")
    if (landing / "_headers").read_bytes() != (workshop / "_headers").read_bytes():
        parser.error("the public pages must share the same static hosting headers")

    shutil.copytree(landing, output)
    shutil.copytree(workshop, output / "workshop", ignore=shutil.ignore_patterns("_headers"))


if __name__ == "__main__":
    main()
