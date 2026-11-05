process PREPARE_FASTA {
    tag "${meta.id}"
    publishDir "${params.outdir}/manifests", mode: 'copy', pattern: '*.sequences.tsv'

    input:
    tuple val(meta), path(fasta, stageAs: 'input.fa')

    path helpers, stageAs: 'helpers'

    output:
    path 'records/*.fa', emit: records
    path '*.sequences.tsv', emit: manifests

    script:
    """
    python3 -B '${helpers}/prepare_fasta.py' '${fasta}' '${meta.id}'
    """
}
