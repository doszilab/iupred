# Optional runtime image. The default profiles pull the base image directly.
# Predictor source and parameters are staged by Nextflow, not baked into this image.
FROM python:3.12-bookworm@sha256:1bc6cb484acf8d7b0393d547ab55c3f147d641bef8adafbf7dfec5ba4d2d99e0
ENV PYTHONDONTWRITEBYTECODE=1
