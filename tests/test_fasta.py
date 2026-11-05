import csv
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from prepare_fasta import parse_fasta, prepare

class FastaTests(unittest.TestCase):
    def test_source_and_header_separators_cannot_collide(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            samples = []
            cases = [
                ('batch', 'protein__000001__seq', 'ACDEFG'),
                ('batch__000001__protein', 'seq', 'HIKLMN'),
                ('batch_', '_protein__000001__seq', 'PQRSTV'),
                ('batch___000001___protein', 'seq', 'WYACDE'),
            ]
            for number, (stem, header, sequence) in enumerate(cases):
                source = root / f'{stem}.fasta'
                source.write_text(f'>{header}\n{sequence}\n')
                output = root / str(number)
                prepare(source, stem, output)
                record = next((output / 'records').glob('*.fa'))
                samples.append(record.name)
                self.assertEqual(parse_fasta(record), [(header, sequence)])
                with (output / f'{stem}.sequences.tsv').open() as handle:
                    rows = list(csv.DictReader(handle, delimiter='\t'))
                self.assertEqual(rows, [{'sample_id': record.stem, 'header': header,
                                         'length': str(len(sequence))}])
            self.assertEqual(len(set(samples)), len(cases),
                             'Different inputs must have distinct published filenames')

    def test_duplicate_headers_remain_distinct(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'input.fa'
            source.write_text('>same description\nacdefg\n>same description\nHIKLMN\n')
            prepare(source, 'input', root)
            files = sorted((root / 'records').glob('*.fa'))
            self.assertEqual(len(files), 2)
            self.assertEqual(parse_fasta(files[0]), [('same', 'ACDEFG')])
            self.assertNotEqual(files[0].name, files[1].name)

    def test_invalid_inputs_are_rejected(self):
        for content in ['', 'ACDEFG', '>empty\n', '>gap\nACD-EFG\n', '>ambiguous\nACDEXG\n']:
            with self.subTest(content=content), tempfile.TemporaryDirectory() as temporary:
                path = Path(temporary) / 'input.fa'
                path.write_text(content)
                with self.assertRaises(ValueError):
                    parse_fasta(path)

    def test_long_headers_are_safe_for_the_legacy_reader(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'input.fa'
            header = 'A' * 1200 + ' original description'
            source.write_text(f'>{header}\nACDEFG\n')
            prepare(source, 'input', root)
            record = next((root / 'records').glob('*.fa'))
            prepared_header, sequence = parse_fasta(record)[0]
            self.assertLessEqual(len(prepared_header), 80)
            self.assertEqual(sequence, 'ACDEFG')
            self.assertIn(header, (root / 'input.sequences.tsv').read_text())

if __name__ == '__main__':
    unittest.main()
