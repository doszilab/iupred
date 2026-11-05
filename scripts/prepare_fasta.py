"""Validate FASTA and write a separate file for every record."""
import csv
from pathlib import Path
import re
import sys

AMINO_ACIDS = frozenset('ACDEFGHIKLMNPQRSTVWY')

def parse_fasta(path):
    records = []
    header = None
    sequence = []
    for number, raw in enumerate(Path(path).read_text().splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith('>'):
            if header is not None:
                records.append((header, ''.join(sequence)))
            header = line[1:].strip()
            if not header:
                raise ValueError(f'Empty FASTA header at line {number}')
            sequence = []
        else:
            if header is None:
                raise ValueError(f'Expected a FASTA header before line {number}')
            sequence.append(''.join(line.split()).upper())
    if header is not None:
        records.append((header, ''.join(sequence)))
    if not records:
        raise ValueError('No FASTA records found')
    for header, sequence in records:
        if not 6 <= len(sequence) <= 39999:
            raise ValueError(f'{header}: expected 6–39999 residues, got {len(sequence)}')
        invalid = set(sequence) - AMINO_ACIDS
        if invalid:
            raise ValueError(f'{header}: unsupported residues/characters: {sorted(invalid)}')
    return records

def prepare(path, source, output=Path('.')):
    records = parse_fasta(path)
    target = output / 'records'
    target.mkdir(parents=True, exist_ok=True)
    with (output / f'{source}.sequences.tsv').open('w') as handle:
        writer = csv.writer(handle, delimiter='\t')
        writer.writerow(['sample_id', 'header', 'length'])
        for index, (header, sequence) in enumerate(records, 1):
            token = re.sub(r'[^A-Za-z0-9_.-]', '_', header.split()[0])
            token = token[:80].strip('.') or 'sequence'
            # Nextflow sanitizes source stems, and token is sanitized above.
            # Neither can contain '~', so component boundaries are unambiguous.
            sample = f'{source}~{index:06d}~{token}'
            (target / f'{sample}.fa').write_text(f'>{token}\n{sequence}\n')
            writer.writerow([sample, header, len(sequence)])

if __name__ == '__main__':
    try:
        prepare(sys.argv[1], sys.argv[2])
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
