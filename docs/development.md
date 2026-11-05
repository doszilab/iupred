# Development

Run and validate this workflow from a terminal using Nextflow. From the
repository root, a quick run with the bundled test inputs is:

```bash
nextflow run . -profile test,docker --outdir results-dev
```

The [validation instructions](../README.md#validation) describe the unit
tests, lint checks, and comparisons with the predictor. Integration
validation builds its direct reference on the host, so the default validation
setup requires Python >=3.10 and a C compiler even when testing a container
profile. Nextflow, Java, and the selected runtime must be available on `PATH`.

## Editing the Python helpers

The helpers use only the Python standard library. Choose any text editor
or IDE. If you use PyCharm to edit the helpers, select a Python >=3.10
interpreter for code inspection. PyCharm is optional; workflow execution and
validation use the terminal commands above and in the README.
