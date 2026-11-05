process PREPARE_TOOL {
    tag tool

    input:
    path original_tool, stageAs: 'original_tool'
    path helpers, stageAs: 'helpers'
    val tool

    output:
    path 'prepared_tool', emit: tool

    script:
    """
    python3 -B '${helpers}/prepare_tool.py' --tool '${tool}' --source '${original_tool}'
    """

    stub:
    """
    mkdir prepared_tool
    printf '{"tool":"${tool}","stub":true}\n' > prepared_tool/installation.json
    """
}
