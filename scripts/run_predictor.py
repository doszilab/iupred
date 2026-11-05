"""Run an original predictor, retaining its complete stdout and attribution."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys

from prepare_fasta import parse_fasta

def run(tool, tool_dir, fasta, mode, output, verbose=False):
    directory = tool_dir.resolve()
    binary = directory / tool
    if not binary.is_file() or not os.access(binary, os.X_OK):
        raise ValueError(f'Original {tool} executable not installed: {binary}')
    records = parse_fasta(fasta)
    if len(records) != 1:
        raise ValueError('Predictor tasks require exactly one FASTA record')
    sequence = records[0][1]
    env = os.environ.copy()
    if tool == 'iupred':
        env['IUPred_PATH'] = str(directory) + os.sep
        command = [str(binary), str(fasta.resolve()), mode]
    else:
        env['ANCHOR_PATH'] = str(directory) + os.sep
        command = [str(binary), str(fasta.resolve())]
        if verbose:
            command.append('-v')
    with output.open('w') as stdout:
        result = subprocess.run(command, env=env, stdout=stdout)
    if result.returncode:
        output.unlink(missing_ok=True)
        raise ValueError(f'{tool} exited with status {result.returncode}')
    text = output.read_text()
    if not text.strip():
        raise ValueError(f'{tool} returned empty output')
    if tool != 'iupred' or mode != 'glob':
        rows = []
        for line in text.splitlines():
            match = re.match(r'^\s*(\d+)\s+([A-Za-z])\s+(\S+)', line)
            if match:
                rows.append((int(match[1]), match[2], float(match[3])))
        if len(rows) != len(sequence):
            raise ValueError(f'{tool}: expected {len(sequence)} residue scores, got {len(rows)}')
        for index, (position, residue, score) in enumerate(rows, 1):
            if position != index or residue != sequence[index - 1]:
                raise ValueError(f'{tool}: residue/position mismatch at {index}')
            if not math.isfinite(score) or not 0 <= score <= 1:
                raise ValueError(f'{tool}: invalid score at {index}: {score}')
    if tool == 'iupred' and mode == 'glob':
        if not re.search(r'^Number of globular domains:\s+\d+', text, re.MULTILINE):
            raise ValueError('IUPred glob output is missing its domain summary')
        _, separator, returned_sequence = text.partition('>')
        reconstructed = ''.join(returned_sequence.splitlines()[1:]).replace(' ', '').upper()
        if not separator or reconstructed != sequence:
            raise ValueError('IUPred glob output does not reproduce the input sequence')
    provenance = {
        'tool': tool, 'generation': 'original', 'stub': False,
        'mode': mode if tool == 'iupred' else None,
        'verbose': verbose if tool == 'anchor' else None,
        'command': command,
        'environment': {('IUPred_PATH' if tool == 'iupred' else 'ANCHOR_PATH'): str(directory) + os.sep},
        'executable_sha256': hashlib.sha256(binary.read_bytes()).hexdigest(),
        'input_sha256': hashlib.sha256(fasta.read_bytes()).hexdigest(),
    }
    installation = directory / 'installation.json'
    if installation.exists():
        provenance['installation'] = json.loads(installation.read_text())
    output.with_suffix('.provenance.json').write_text(json.dumps(provenance, indent=2) + '\n')

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tool', choices=['iupred', 'anchor'], required=True)
    parser.add_argument('--tool-dir', type=Path, required=True)
    parser.add_argument('--fasta', type=Path, required=True)
    parser.add_argument('--mode', choices=['long', 'short', 'glob'], default='long')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--verbose', action='store_true', help='Original ANCHOR detailed output (-v)')
    args = parser.parse_args()
    try:
        run(args.tool, args.tool_dir, args.fasta, args.mode, args.output, args.verbose)
    except (OSError, ValueError) as exc:
        args.output.unlink(missing_ok=True)
        sys.exit(str(exc))
