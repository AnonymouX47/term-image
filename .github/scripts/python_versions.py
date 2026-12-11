#!/usr/bin/env python3
"""Retrieve supported Python versions for a Python project.

- Derives the minimum supported Python version from the project metadata.
- Assumes the version of the executing interpreter to be the latest supported.
- Computes the full list of supported versions.
- Optionally checks that the project metadata lists all supported Python versions;
  no more, no less.

Prints the following to STDOUT:
```
minimum=<minimum version>
latest=<latest version>
freethreaded=<latest free-threaded version>
versions=<array of supported Python versions>
```
"""

import argparse
import json
import sys
import tomllib
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__.partition("\n")[0],
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "pyproject",
        metavar="PYPROJECT",
        nargs="?",
        type=Path,
        default=Path("./pyproject.toml"),
        help="path to pyproject.toml",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="check that the project metadata lists all supported Python versions; "
        "no more, no less",
    )

    return parser.parse_args()


def get_python_versions(pyproject: dict[str, Any]) -> tuple[str, ...]:
    requires_python = pyproject["project"]["requires-python"]

    minimum = requires_python.partition(",")[0].removeprefix(">=")
    print(f"{minimum=!s}")

    latest = f"{sys.version_info.major}.{sys.version_info.minor}"
    print(f"{latest=!s}")

    freethreaded = f"{latest}t"
    print(f"{freethreaded=!s}")

    minimum_minor = int(minimum.split(".")[1])
    latest_minor = int(latest.split(".")[1])
    if minimum_minor > latest_minor:
        sys.exit(
            f"Interpreter version ({latest}) is older than "
            f"minimum version ({minimum})"
        )

    versions = [f"3.{minor}" for minor in range(minimum_minor, latest_minor + 1)]
    versions[0] = minimum  # In case it specifies a patch version
    print(f"versions={json.dumps(versions)}")

    return tuple(versions)


def check_version_classifiers(
    pyproject: dict[str, Any], versions: tuple[str, ...]
) -> None:
    versions_no_patch = list(versions)
    minimum_parts = versions[0].split(".")
    if len(minimum_parts) > 2:
        versions_no_patch[0] = ".".join(minimum_parts[:2])

    classifiers = pyproject["project"]["classifiers"]
    supported = set(versions_no_patch)
    unsupported = set()
    classifier_parts_2 = ("Programming Language", "Python")

    for classifier in classifiers:
        classifier_parts = tuple(map(str.strip, classifier.split("::")))
        if (
            classifier_parts[:2] == classifier_parts_2
            and len(classifier_parts) > 2
            and classifier_parts[2] != "3"
        ):
            version = classifier_parts[2]
            if version in supported:
                supported.remove(version)
            else:
                unsupported.add(version)

    if supported:
        print(
            f"Supported Python versions not listed in project classifiers: "
            f"{sorted(supported)}",
            file=sys.stderr,
        )
    if unsupported:
        print(
            f"Unsupported Python versions listed in project classifiers: "
            f"{sorted(unsupported)}",
            file=sys.stderr,
        )

    if supported or unsupported:
        sys.exit(1)


def main() -> None:
    args = parse_args()

    with open(args.pyproject, "rb") as pyproject_file:
        pyproject = tomllib.load(pyproject_file)

    versions = get_python_versions(pyproject)
    if args.check:
        check_version_classifiers(pyproject, versions)


if __name__ == "__main__":
    main()
