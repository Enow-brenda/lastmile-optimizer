FROM apache/spark:3.5.1-python3

USER root

# Extra Python libraries used by the Phase 3-5 pipeline scripts.
RUN pip install --no-cache-dir \
    pandas \
    pyarrow \
    minio \
    python-dotenv \
    pymongo

WORKDIR /opt/lastmile

# Only the pipeline code is baked in; data and ml are mounted at runtime so
# generated artefacts persist on the host and models are shared with the backend.
COPY spark ./spark
COPY scripts ./scripts

ENV PYTHONPATH=/opt/lastmile:/opt/spark/python:/opt/spark/python/lib/py4j-0.10.9.7-src.zip:/opt/spark/python/lib/pyspark.zip \
    PYTHONUNBUFFERED=1

ENTRYPOINT ["/bin/bash", "-lc"]
