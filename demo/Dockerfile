# The demo in one container: PostgreSQL, the web app, and ten shops already played forward.
FROM postgres:18-trixie
RUN apt-get update && apt-get install -y --no-install-recommends python3-venv \
    && rm -rf /var/lib/apt/lists/* && python3 -m venv /opt/app && install -d -o postgres /srv/pg
WORKDIR /srv/fiveshelves
COPY pyproject.toml README.md ./
COPY src src
RUN /opt/app/bin/pip install --no-cache-dir .
COPY examples examples
COPY demo demo
ENV PGDATA=/srv/pg/data DATABASE_URL=postgresql://postgres@/postgres?host=/tmp \
    PATH=/opt/app/bin:/usr/lib/postgresql/18/bin:$PATH PYTHONPATH=. OMP_NUM_THREADS=2
USER postgres
RUN initdb --auth=trust --encoding=UTF8 --locale=C.UTF-8 >/dev/null \
    && printf "listen_addresses = ''\nunix_socket_directories = '/tmp'\nshared_buffers = 64MB\nmax_connections = 30\n" >> "$PGDATA/postgresql.conf" \
    && pg_ctl start --wait --silent --log=/tmp/pg.log && python demo/replay.py \
    && psql -h /tmp -qc 'VACUUM ANALYZE' && pg_ctl stop --wait --silent
EXPOSE 8080
ENTRYPOINT ["sh", "demo/start.sh"]
