"""Guard the unmodified, source-only predictor included in a checkout."""
import hashlib
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class BundleTests(unittest.TestCase):
    def test_original_files_match_recorded_checksums(self):
        tool = json.loads((ROOT / 'project.json').read_text())['tool']
        bundle = ROOT / tool
        metadata = json.loads((bundle / 'source.json').read_text())
        self.assertEqual(metadata['tool'], tool)
        self.assertEqual(metadata['version'], '1.0')
        self.assertIn('LICENSE', metadata['sha256'])
        self.assertIn(f'{tool}.c', metadata['sha256'])
        for filename, expected in metadata['sha256'].items():
            with self.subTest(filename=filename):
                self.assertEqual(hashlib.sha256((bundle / filename).read_bytes()).hexdigest(), expected)
        self.assertFalse((bundle / tool).exists(), 'Do not bundle a host-compiled executable')


if __name__ == '__main__':
    unittest.main()
