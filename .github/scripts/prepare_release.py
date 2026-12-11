#!/usr/bin/env python3
"""Check a release and prepare its GitHub release title and notes.

- Checks that the wheel and sdist in DIST_DIR are for the version named by TAG.
- Writes OUT_DIR/title.txt: the version number, followed by the subject of the
  tag's annotation (if any).
- Writes OUT_DIR/notes.md: the CHANGELOG section for the version (without its
  heading), preceded by a "Highlights" section containing the body of the tag's
  annotation (if any).
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

# NOTE: This is simplified according to this project's use.
# Also, build meta is considered a local identifier by the Python version spec and
# such versions shouldn't be published.
SEMVER_PATTERN = re.compile(
    r"^(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)"
    r"(?:-(?P<pre_label>alpha|beta|rc|dev)(?:\.(?P<pre_num>\d+))?)?$"
)

PRE_RELEASE_MAP = {
    "alpha": "a",
    "beta": "b",
    "rc": "rc",
    "dev": ".dev",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__.partition("\n")[0],
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "tag",
        metavar="TAG",
        help="git tag for the release",
    )
    parser.add_argument(
        "--dist-dir",
        metavar="DIST_DIR",
        type=Path,
        default=Path("dist"),
        help="directory containing the built wheel and sdist files",
    )
    parser.add_argument(
        "--out-dir",
        metavar="OUT_DIR",
        type=Path,
        default=Path("release"),
        help="output directory where the title and notes will be written",
    )
    parser.add_argument(
        "--changelog",
        metavar="CHANGELOG",
        type=Path,
        default=Path("CHANGELOG.md"),
        help="path to CHANGELOG.md",
    )

    return parser.parse_args()


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def check_tag(tag: str) -> None:
    """Validate a git tag."""
    if not tag.startswith("v"):
        sys.exit(f"Tag name does not start with a 'v': {tag!r}")

    ref = f"refs/tags/{tag}"
    try:
        ref_type = git("cat-file", "-t", ref)
    except subprocess.CalledProcessError:
        sys.exit(f"No such tag {tag!r}")

    if ref_type != "tag":
        sys.exit(f"Tag {tag!r} has invalid ref type {ref_type!r}... What?!")


def semver_to_pep(version: str) -> str:
    """Convert a SemVer string to a PEP 440 version."""
    match = SEMVER_PATTERN.match(version)
    if not match:
        sys.exit(f"Invalid SemVer version: {version!r}")

    pep_version = f"{match['major']}.{match['minor']}.{match['patch']}"
    pre_label = match["pre_label"]
    if pre_label:
        pre_num = match["pre_num"] or "0"
        pep_version += f"{PRE_RELEASE_MAP[pre_label]}{pre_num}"

    return pep_version


def check_dist(version: str, dist_dir: Path) -> None:
    """Check that the distribution artifacts in *dist_dir* are for the given version."""
    try:
        found = set(
            path.name
            for path in dist_dir.iterdir()
            if not path.name.startswith(".")  # e.g .gitignore
        )
    except OSError as err:
        sys.exit(str(err))

    pep_version = semver_to_pep(version)
    expected = {
        f"term_image-{pep_version}-py3-none-any.whl",
        f"term_image-{pep_version}.tar.gz",
    }

    if found != expected:
        sys.exit(f"Expected {sorted(expected)} in '{dist_dir}/', found {sorted(found)}")


def get_version_changelog(changelog_path: Path, version: str) -> str:
    """Extract the changelog for a given version."""
    heading = re.compile(rf"^## \[{re.escape(version)}\]( |$)")
    body: list[str] | None = None

    for line in changelog_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            if body is not None:
                break
            if heading.match(line):
                body = []
        elif body is not None:
            body.append(line)

    changelog = "\n".join(body or ()).strip()
    if not changelog:
        sys.exit(f"CHANGELOG.md has no (or an empty) section for version {version}")

    changelog = f"## Changelog\n\n{changelog}"

    return changelog


def get_tag_annotation(tag: str) -> tuple[str, str]:
    """Return the (subject, body) of an annotated tag."""
    ref = f"refs/tags/{tag}"
    subject = git("for-each-ref", "--format=%(contents:subject)", ref)
    body = git("for-each-ref", "--format=%(contents:body)", ref)

    # Strip the signature from a signed tag's annotation
    body = re.sub(r"-----BEGIN (PGP|SSH) SIGNATURE-----.*", "", body, flags=re.S)

    return subject, body.strip()


def main() -> None:
    args = parse_args()

    check_tag(args.tag)

    version = args.tag.removeprefix("v")
    check_dist(version, args.dist_dir)

    title, highlights = get_tag_annotation(args.tag)
    title = f"{version} ({title})" if title else version

    notes = get_version_changelog(args.changelog, version)
    if highlights:
        notes = f"## Highlights\n\n{highlights}\n\n{notes}"

    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "title.txt").write_text(title, encoding="utf-8")
    (args.out_dir / "notes.md").write_text(notes, encoding="utf-8")


if __name__ == "__main__":
    main()
