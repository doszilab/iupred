# IUPred 1.0: Nextflow

A standalone Nextflow workflow for the **IUPred 1.0** predictor,
developed by our laboratory. The C source, parameter files and license
are bundled in [`iupred/`](iupred/).

## Quick start

Install Nextflow, compatible Java, and Docker. Run the workflow from
[`doszilab/iupred`](https://github.com/doszilab/iupred) with your FASTA file:

```bash
nextflow run doszilab/iupred --input proteins.fasta -profile docker
nextflow run doszilab/iupred --input proteins.fasta -profile docker --mode short
```

Nextflow fetches the repository, including the predictor source and data. Docker
pulls the pinned public Python build image. The workflow compiles the predictor
inside that runtime and runs one task per sequence. No separate predictor download,
local installation, Docker build or host C compiler is needed for this profile.

To run an existing checkout:

```bash
nextflow run . --input proteins.fasta -profile docker
nextflow run . -profile test,docker
```

For reproducible published runs, select a release with `-r v0.1.0` after that tag
has been created. FASTA files containing multiple records and quoted file globs
are supported:

```bash
nextflow run . --input 'inputs/*.fasta' -profile docker --outdir results
```

Use `--mode long` (default), `--mode short`, and `--mode glob`. The `glob` mode
returns domain coordinates and a sequence annotated using letter case instead
of a disorder table with one row per residue.

## Requirements and other runtimes

Nextflow >=26.04.0 and compatible Java are required. Validation uses Nextflow
26.04.0 with the strict parser and Java 17 on Linux. Other Nextflow releases,
remote cluster executors and hosts running other operating systems have not yet
been verified.

From a local checkout, choose the runtime already installed on your machine:

```bash
# Docker: pulls the public runtime automatically
nextflow run . --input proteins.fasta -profile docker

# Apptainer: pulls and converts the same public runtime automatically
nextflow run . --input proteins.fasta -profile apptainer

# Conda: creates an environment containing Python and a C compiler
nextflow run . --input proteins.fasta -profile conda

# Native: requires Python >=3.10 and a C compiler on PATH
nextflow run . --input proteins.fasta
```

Docker and Apptainer use `python:3.12-bookworm` pinned by its
SHA-256 digest for multiple platforms in `nextflow.config`. This public image
already includes Python, GCC, Bash and process utilities. The optional `Dockerfile` describes a custom
runtime based on that image; building it is not part of the default setup.

Apptainer accepts `--apptainer_image /path/to/runtime.sif` as an optional offline
override. Conda creates this workflow's environment on first use and caches it
under `.local/conda/`. Subsequent runs reuse that environment.

## Parameters

| Parameter | Default | Purpose |
| --- | --- | --- |
| `--input` | required | FASTA path or quoted glob; each file may contain multiple records |
| `--outdir` | `results` | Published output directory |
| `--tool_dir` | bundled `iupred/` directory | Optional alternate source distribution |
| `--mode` | `long` | `long`, `short`, or `glob` |
| `--container_image` | pinned public Python image | Override the Docker/Apptainer runtime |
| `--apptainer_image` | unset | Optional local SIF override |

An alternate `--tool_dir` must contain the predictor's C source, required parameter
files, README and license. A binary alone is insufficient. Existing installations
under `.local/tool` can still be used with `--tool_dir .local/tool`.

## Inputs and outputs

Records must contain 6 to 39999 residues from the 20 standard amino acids. Lowercase
and sequence whitespace are normalized. Ambiguous residues, gaps, stop characters
and malformed FASTA records are rejected. Duplicate headers remain separate
records. Files with colliding sanitized filename stems must be renamed or run
separately.

```text
results/
  <sample>.iupred.<mode>.txt
  <sample>.iupred.<mode>.provenance.json
  manifests/<input>.sequences.tsv
```

Sample IDs use the input stem, record index and sanitized FASTA ID, for example
`proteins~000001~first_sequence`. The separator cannot occur inside a sanitized
component, preventing distinct inputs from overwriting one another. This replaces
the earlier `__` separator format; use a fresh output directory when switching.
Input headers and sequence lengths are preserved in the manifests. Short
sanitized task headers protect the C readers' header buffers, which have
fixed sizes.

The complete predictor stdout is retained, including attribution and annotations
for domains or binding regions. Provenance records the command, environment
variables for data paths, compiler, version, source/data/executable checksums,
and upstream archive metadata.
The bundled `source.json` records the upstream archive URL and checksums.

`PREPARE_TOOL` builds the supplied C source once per run, in the selected runtime.
`PREPARE_FASTA` validates and splits the inputs. Prediction tasks verify returned
residue positions, sequence identity and scores. `-resume` can reuse completed
tasks. Compilation writes into task work directories; the bundled source files
remain unchanged and no executable compiled on the host is distributed.

## Validation

Run the tests from the repository root in a clean checkout. An installed
`.local/tool` is not required.

Running `scripts/validate_integration.py` requires **Python >=3.10 and a C
compiler on the host**, alongside Nextflow, Java, and the runtime being tested.
The script compiles an independent reference executable locally, including
when testing the Docker, Conda, or Apptainer profile. It uses `cc` by default;
set `CC` to select another compiler.

Ordinary prediction runs with `-profile docker` compile inside the container
and require neither host Python nor a host C compiler.

Validation commands:

```bash
python3 -m unittest discover -s tests -v
nextflow lint .
python3 scripts/validate_integration.py
python3 scripts/validate_integration.py --profile docker
python3 scripts/validate_integration.py --profile conda
python3 scripts/validate_integration.py --profile apptainer
```

Integration tests independently compile a direct reference from the bundled
C source, then compare actual Nextflow outputs with the reference
byte for byte in every supported mode. They cover FASTA files with one or
multiple records, repeated headers,
and the previously colliding filename/header combinations. They verify that every
input record has its own prediction, provenance file and manifest entry, and
check unchanged source/data checksums and archive provenance. A repeat run with
`-resume` must reuse every completed task and leave the predictions unchanged.

Use `--reference-tool-dir /path/to/independent/installation` on the
validation script to compare against an existing executable instead. That
reference directory must also contain the predictor source and parameter files.
This option skips compilation of the direct reference. Validation using a
container profile can then use that executable without a host C compiler.
Reports are written to `.local/validation-<profile>.json`.

The [GitHub Actions workflow](.github/workflows/ci.yml) runs unit tests,
Nextflow lint with no warnings, stub checks, and full native and Docker
prediction parity tests.
Stub runs (`nextflow run . -profile test -stub-run`) only check workflow structure;
their `*.stub.txt` files contain no prediction scores.

Parity with the predictor website remains unverified. Executable parity checks
are independent of website availability and are not a test of biological accuracy.

## Development

See the [developer notes](docs/development.md) for editing the helpers and
running development checks from the command line.

## Licensing and repository contents

The bundled source and parameter files retain their historical academic
license in [`iupred/LICENSE`](iupred/LICENSE). Their license terms still apply;
bundling does not change them. Publication of these files must be authorized by
the rights holder. Licensing of the laboratory's wrapper code is a separate decision;
a wrapper `LICENSE` file has not been added.

The repository includes source, parameter files, provenance metadata, documentation
and test inputs. Compiled executables, downloaded archives, local installations,
container SIFs, IDE settings, work directories and generated results are excluded
from version control.

## Citation

Dosztányi et al. (2005), *The Pairwise Energy Content Estimated from Amino Acid
Composition Discriminates between Folded and Intrinsically Unstructured Proteins*.
https://doi.org/10.1016/j.jmb.2005.01.071
