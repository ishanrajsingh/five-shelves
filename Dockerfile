FROM python:3.13-slim
WORKDIR /srv/fiveshelves
COPY pyproject.toml README.md ./
COPY src src
RUN pip install --no-cache-dir . && useradd --no-create-home app
USER app
EXPOSE 8000
CMD ["fiveshelves", "serve", "--host", "0.0.0.0"]
