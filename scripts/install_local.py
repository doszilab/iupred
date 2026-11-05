"""Build a supplied original source distribution into this project's local tools."""
import argparse
from pathlib import Path
import json
import subprocess
import tempfile

from tool_installation import build

ROOT = Path(__file__).resolve().parents[1]


def install(source, source_url=None, archive_sha256=None):
    tool = json.loads((ROOT / 'project.json').read_text())['tool']
    destination = ROOT / '.local' / 'tool'
    destination.parent.mkdir(exist_ok=True)
    if destination.exists() and list(destination.iterdir()):
        raise ValueError(f'{destination} is already populated; move it aside before installing another release')
    with tempfile.TemporaryDirectory(prefix='install-', dir=destination.parent) as temporary:
        package = Path(temporary) / 'package'
        manifest = build(tool, source, package, source_url, archive_sha256)
        if destination.exists():
            destination.rmdir()
        package.rename(destination)
    print(f'Installed original {tool} {manifest["version"]}: {destination}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Unpacked original source distribution directory')
    parser.add_argument('--source-url', help='Original download URL, for provenance')
    parser.add_argument('--archive-sha256', help='Original archive checksum, for provenance')
    args = parser.parse_args()
    try:
        install(args.source, args.source_url, args.archive_sha256)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f'{exc}\n')
