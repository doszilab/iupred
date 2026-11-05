"""PyCharm-friendly launcher; forwards arguments to Nextflow."""
from pathlib import Path
import shutil
import subprocess
import sys

if __name__ == '__main__':
    nextflow = shutil.which('nextflow')
    if not nextflow:
        sys.exit('Nextflow is not on PATH. Install it or add its directory to the PyCharm run environment.')
    root = Path(__file__).resolve().parents[1]
    sys.exit(subprocess.call([nextflow, 'run', str(root), *sys.argv[1:]], cwd=root))
