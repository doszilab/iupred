"""Compare actual Nextflow predictions with direct runs of the original program."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

from prepare_fasta import parse_fasta, prepare

ROOT = Path(__file__).resolve().parents[1]


def validate(profile=None, apptainer_image=None, reference_tool_dir=None):
    if apptainer_image is not None:
        if not apptainer_image.is_file():
            raise ValueError('The supplied --apptainer-image file does not exist')
        apptainer_image = apptainer_image.resolve()
    tool = json.loads((ROOT / 'project.json').read_text())['tool']
    bundled = ROOT / tool
    bundle_metadata = json.loads((bundled / 'source.json').read_text())
    settings = [('long', False), ('short', False), ('glob', False)] if tool == 'iupred' else [('long', False), ('long', True)]
    reports = []
    with tempfile.TemporaryDirectory(prefix=f'{tool}-integration-') as temporary:
        temporary = Path(temporary)
        if reference_tool_dir is None:
            # Build the direct reference independently of the workflow's builder.
            # A clean checkout needs no pre-existing .local/tool installation.
            installed = temporary / 'direct_tool'
            shutil.copytree(bundled, installed)
            compiler = shlex.split(os.environ.get('CC', 'cc'))
            compilation = subprocess.run([*compiler, f'{tool}.c', '-O2', '-o', tool, '-lm'],
                                         cwd=installed, capture_output=True, text=True)
            if compilation.returncode:
                raise ValueError(f'Direct reference compilation failed:\n{compilation.stdout}{compilation.stderr}')
        else:
            installed = reference_tool_dir.resolve()
        binary = installed / tool
        if not binary.is_file():
            raise ValueError(f'Direct reference executable is missing: {binary}')
        inputs = temporary / 'inputs'
        inputs.mkdir()
        multi = ROOT / 'tests/data/proteins.fasta'
        (inputs / 'multi.fasta').write_bytes(multi.read_bytes())
        first_header, first_sequence = parse_fasta(multi)[0]
        (inputs / 'single.fasta').write_text(f'>{first_header}\n{first_sequence}\n')
        # Duplicate headers must still yield separate Nextflow tasks and outputs.
        (inputs / 'duplicates.fasta').write_text(f'>same\n{first_sequence}\n>same\n{first_sequence}\n')
        # These distinct inputs used to publish the same composite sample ID.
        second_sequence = parse_fasta(multi)[1][1]
        (inputs / 'batch.fasta').write_text(f'>protein__000001__seq\n{first_sequence}\n')
        (inputs / 'batch__000001__protein.fasta').write_text(f'>seq\n{second_sequence}\n')
        sources = sorted(inputs.glob('*.fasta'))
        expected_count = sum(len(parse_fasta(source)) for source in sources)
        expected = temporary / 'expected'
        expected.mkdir()
        for source in sources:
            # Separate directories prevent the reference setup itself from
            # silently overwriting colliding filenames and hiding lost results.
            prepare(source, source.stem, expected / source.stem)
        records = sorted(expected.glob('*/records/*.fa'))
        if len(records) != expected_count:
            raise ValueError('Reference preparation lost FASTA records')
        for mode, verbose in settings:
            setting = mode if tool == 'iupred' else ('verbose' if verbose else 'default')
            output = temporary / setting
            command = ['nextflow', 'run', str(ROOT), '--input', str(inputs / '*.fasta'), '--outdir', str(output), '-ansi-log', 'false']
            if profile:
                command += ['-profile', profile]
            if profile == 'apptainer' and apptainer_image is not None:
                command += ['--apptainer_image', str(apptainer_image)]
            command += ['--mode', mode] if tool == 'iupred' else ['--verbose', str(verbose).lower()]
            env = dict(os.environ, NXF_OFFLINE='true', NXF_DISABLE_CHECK_LATEST='true')
            result = subprocess.run(command, cwd=temporary, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if result.returncode:
                raise ValueError(f'Nextflow failed for {setting}:\n{result.stdout}')
            suffix = f'.{mode}' if tool == 'iupred' else ('.verbose' if verbose else '')
            predictions = sorted(output.glob(f'*.{tool}{suffix}.txt'))
            if len(predictions) != expected_count:
                raise ValueError(f'Expected {expected_count} predictions for {setting}; got {len(predictions)}')
            provenance_files = list(output.glob(f'*.{tool}{suffix}.provenance.json'))
            if len(provenance_files) != expected_count:
                raise ValueError(f'Expected {expected_count} provenance files; got {len(provenance_files)}')
            for fasta in records:
                direct_env = os.environ.copy()
                direct_env['IUPred_PATH' if tool == 'iupred' else 'ANCHOR_PATH'] = str(installed) + os.sep
                direct_command = [str(binary), str(fasta)]
                direct_command += [mode] if tool == 'iupred' else (['-v'] if verbose else [])
                direct = subprocess.check_output(direct_command, env=direct_env)
                predicted = output / f'{fasta.stem}.{tool}{suffix}.txt'
                if predicted.read_bytes() != direct:
                    raise ValueError(f'Nextflow output differs from the direct original run: {predicted.name}')
                provenance = json.loads(predicted.with_suffix('.provenance.json').read_text())
                if provenance['stub'] or provenance['installation']['version'] != '1.0':
                    raise ValueError(f'Invalid original-tool provenance: {predicted.name}')
                source_name = f'{tool}.c'
                original_hash = hashlib.sha256((installed / source_name).read_bytes()).hexdigest()
                if provenance['installation']['sha256'][source_name] != original_hash:
                    raise ValueError('The workflow did not use the original source')
                for filename, checksum in bundle_metadata['sha256'].items():
                    if provenance['installation']['sha256'].get(filename) != checksum:
                        raise ValueError(f'Bundled source/data changed in the workflow: {filename}')
                for field in ('source_url', 'archive_sha256'):
                    if provenance['installation'][field] != bundle_metadata[field]:
                        raise ValueError(f'Missing bundle provenance: {field}')
            manifests = sorted((output / 'manifests').glob('*.sequences.tsv'))
            if len(manifests) != len(sources):
                raise ValueError('Missing source FASTA manifests')
            manifest_ids = []
            for source in sources:
                with (output / 'manifests' / f'{source.stem}.sequences.tsv').open() as handle:
                    rows = list(csv.DictReader(handle, delimiter='\t'))
                originals = parse_fasta(source)
                if [(row['header'], int(row['length'])) for row in rows] != [
                    (header, len(sequence)) for header, sequence in originals
                ]:
                    raise ValueError(f'Incorrect manifest for {source.name}')
                manifest_ids.extend(row['sample_id'] for row in rows)
            if len(set(manifest_ids)) != expected_count:
                raise ValueError('Manifest sample IDs are not globally unique')
            if set(manifest_ids) != {fasta.stem for fasta in records}:
                raise ValueError('Manifest sample IDs do not match prepared records')
            reports.append({'setting': setting, 'predictions_compared': len(records), 'match': 'byte-for-byte'})
            print(f'{tool} {setting}: {len(records)} Nextflow predictions match direct original runs byte-for-byte', flush=True)
        # Container tasks must not write Python bytecode into staged helper
        # directories: those writes change input hashes and break -resume.
        before_resume = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in predictions}
        trace = temporary / 'resume-trace.tsv'
        resumed = subprocess.run([*command, '-resume', '-with-trace', str(trace)],
                                 cwd=temporary, env=env, text=True,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if resumed.returncode:
            raise ValueError(f'Nextflow resume failed:\n{resumed.stdout}')
        with trace.open() as handle:
            statuses = [row['status'] for row in csv.DictReader(handle, delimiter='\t')]
        if len(statuses) != expected_count + len(sources) + 1 or set(statuses) != {'CACHED'}:
            raise ValueError(f'Resume did not reuse all completed tasks: {statuses}')
        if before_resume != {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in predictions}:
            raise ValueError('Resume changed published predictions')
        print(f'{tool} resume: all {len(statuses)} tasks cached; outputs unchanged', flush=True)
    status = {'tool': tool, 'profile': profile or 'local', 'checks': reports,
              'resume': {'cached_tasks': len(statuses), 'outputs_unchanged': True}}
    if apptainer_image is not None:
        status['apptainer_image'] = str(apptainer_image)
        status['apptainer_image_sha256'] = hashlib.sha256(apptainer_image.read_bytes()).hexdigest()
    destination = ROOT / '.local' / f'validation-{profile or "local"}.json'
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(json.dumps(status, indent=2) + '\n')
    return status


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', choices=['docker', 'conda', 'apptainer'])
    parser.add_argument('--apptainer-image', type=Path, help='Optional local SIF override for Apptainer')
    parser.add_argument('--reference-tool-dir', type=Path,
                        help='Optional independently installed original executable and source/data')
    args = parser.parse_args()
    try:
        validate(args.profile, args.apptainer_image, args.reference_tool_dir)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f'{exc}\n')
