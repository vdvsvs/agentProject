ARG PYTHON_IMAGE=python:3.11-slim@sha256:e88e9763f943ec1834f992a4b51e0f24500486803e8bc534e5767af9ea65f6ce
FROM ${PYTHON_IMAGE} AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.lock .
ARG PIP_INDEX_URL=https://pypi.org/simple
RUN pip install --no-cache-dir --require-hashes --only-binary=:all: -r requirements.lock
RUN useradd --uid 10001 --create-home app \
    && mkdir /data \
    && chown app:app /data
COPY demo_agent.py knowledge_agent.py chunking.py model_config.json web_server.py web_access.py agent_tools.py graph_agent.py vector_search.py bm25_search.py mcp_server.py mcp_client.py ./
COPY web/ web/
COPY sample_docs/ sample_docs/

USER app
EXPOSE 8000
CMD ["python", "web_server.py", "--host", "0.0.0.0", "--port", "8000"]

FROM runtime AS test
USER root
COPY requirements-dev.lock .
RUN pip install --no-cache-dir --require-hashes --only-binary=:all: -r requirements-dev.lock
COPY test_*.py eval_demo.py eval_answers.py eval_retrieval.py ./
COPY evaluation/ evaluation/
USER app
RUN python -m pytest -q -p no:cacheprovider \
    && python eval_answers.py --output /tmp/evaluation.json \
    && python eval_retrieval.py --repeats 1 --warmup 0 --output /tmp/retrieval.json

FROM runtime AS production
