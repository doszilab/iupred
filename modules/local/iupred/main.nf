process IUPRED {
    tag "${meta.id}"
    publishDir "${params.outdir}", mode: 'copy'

    input:
    tuple val(meta), path(fasta, stageAs: 'sequence.fa')
    path tool_dir, stageAs: 'predictor'
    path helpers, stageAs: 'helpers'
    val mode

    output:
    tuple val(meta), path('*.iupred*.txt'), emit: predictions
    path '*.provenance.json', emit: provenance

    script:
    def suffix = ".${mode}"
    """
    python3 -B '${helpers}/run_predictor.py' \
        --tool iupred --tool-dir '${tool_dir}' --fasta '${fasta}' \
        --mode '${mode}' --output '${meta.id}.iupred${suffix}.txt'
    """

    stub:
    """
    printf '# STUB ONLY: no IUPred predictions were calculated\n' > '${meta.id}.iupred.stub.txt'
    printf '{"tool":"iupred","stub":true}\n' > '${meta.id}.provenance.json'
    """
}
