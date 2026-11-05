"""Build the original tool inside the current Nextflow execution environment."""
import argparse
from pathlib import Path
import subprocess

from tool_installation import build

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tool', choices=['iupred', 'anchor'], required=True)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--destination', type=Path, default=Path('prepared_tool'))
    args = parser.parse_args()
    try:
        manifest = build(args.tool, args.source, args.destination)
        print(f'Built original {args.tool} {manifest["version"]}')
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f'{exc}\n')
