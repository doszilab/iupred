"""Build an unchanged original predictor and record its source/data checksums."""
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess


def build(tool, source, destination, source_url=None, archive_sha256=None):
    source = Path(source).resolve()
    destination = Path(destination).resolve()
    label = {'iupred': 'IUPred', 'anchor': 'ANCHOR'}[tool]
    required = {
        'iupred': ['iupred.c', 'ss', 'ss_casp', 'histo', 'histo_casp', 'README', 'LICENSE'],
        'anchor': ['anchor.c', 'anchordata', 'README', 'LICENSE'],
    }[tool]
    missing = [name for name in required if not (source / name).is_file()]
    if missing:
        raise ValueError(f'Incomplete original {label} distribution: missing {", ".join(missing)}')
    readme = (source / 'README').read_text(encoding='latin-1')
    version = re.search(rf'{label}\s+Version\s+(\S+)', readme)
    if not version:
        raise ValueError(f'Cannot identify original {label} version from its README')
    compiler = shlex.split(os.environ.get('CC', 'cc'))
    if not compiler or not shutil.which(compiler[0]):
        raise ValueError('A C compiler is required. Install GCC or use the Docker/Conda profile.')
    shutil.copytree(source, destination, ignore=shutil.ignore_patterns(
        '.git', '.idea', '.venv', '__pycache__', tool, 'installation.json',
    ))
    command = [*compiler, f'{tool}.c', '-O2', '-o', tool, '-lm']
    subprocess.run(command, cwd=destination, check=True)
    compiler_version = subprocess.check_output([*compiler, '--version'], text=True).splitlines()[0]
    upstream = {}
    for metadata_name in ('source.json', 'installation.json'):
        metadata = source / metadata_name
        if metadata.is_file():
            upstream = json.loads(metadata.read_text())
            break
    manifest = {
        'tool': tool,
        'version': version[1],
        'generation': 'original',
        'stub': False,
        'source_url': source_url or upstream.get('source_url'),
        'archive_sha256': archive_sha256 or upstream.get('archive_sha256'),
        'compiler': compiler_version,
        'build_command': command,
        'sha256': {
            str(p.relative_to(destination)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(destination.rglob('*')) if p.is_file()
        },
    }
    (destination / 'installation.json').write_text(json.dumps(manifest, indent=2) + '\n')
    return manifest
