import os
import shutil
import subprocess

import psycopg
import pytest

from parity import resets

REDIS = os.environ.get("PARITY_REAL_REDIS")
MONGO = os.environ.get("PARITY_REAL_MONGO")
MYSQL = os.environ.get("PARITY_REAL_MYSQL")
DOCKER = os.environ.get("PARITY_REAL_DOCKER")
SEED = ("DROP TABLE IF EXISTS items; CREATE TABLE items (name text); "
        "INSERT INTO items VALUES ('cup');")


def sh(cmd, cwd):
    r = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True)
    assert r.returncode == 0, f"{cmd}\n{r.stderr}"
    return r.stdout.strip()


def reset(spec, cwd):
    sh(resets.command(spec, ""), cwd)


@pytest.mark.skipif(not shutil.which("psql"), reason="needs psql")
def test_postgres(tmp_path, pg_url):
    (tmp_path / "reset.sql").write_text(SEED)
    spec = {"kind": "postgres", "url": pg_url, "sql": "reset.sql"}
    reset(spec, tmp_path)
    with psycopg.connect(pg_url, autocommit=True) as c:
        c.execute("INSERT INTO items VALUES ('junk')")
        reset(spec, tmp_path)
        assert c.execute("SELECT name FROM items").fetchall() == [("cup",)]


@pytest.mark.skipif(not REDIS, reason="set PARITY_REAL_REDIS=redis://host:port/15")
def test_redis(tmp_path):
    sh(f"redis-cli -u {REDIS} SET cart:1 cup", tmp_path)
    reset({"kind": "redis", "url": REDIS}, tmp_path)
    assert sh(f"redis-cli -u {REDIS} DBSIZE", tmp_path) == "0"


@pytest.mark.skipif(not MONGO or not shutil.which("mongosh"),
                    reason="set PARITY_REAL_MONGO=mongodb://host/db and install mongosh")
def test_mongodb(tmp_path):
    (tmp_path / "items.json").write_text('{"_id": 1, "name": "cup"}')
    sh(f"mongoimport --quiet --uri {MONGO} -c items --drop items.json", tmp_path)
    sh(f"mongodump --quiet --uri {MONGO} --out seed", tmp_path)
    (tmp_path / "junk.json").write_text('{"_id": 2, "name": "junk"}')
    sh(f"mongoimport --quiet --uri {MONGO} -c items junk.json", tmp_path)
    sh(f"mongoimport --quiet --uri {MONGO} -c extra junk.json", tmp_path)
    reset({"kind": "mongodb", "url": MONGO, "dump": "seed"}, tmp_path)
    assert sh(f"mongoexport --quiet --uri {MONGO} -c items", tmp_path) == '{"_id":1,"name":"cup"}'
    assert sh(f"mongoexport --quiet --uri {MONGO} -c extra", tmp_path) == ""


@pytest.mark.skipif(not MYSQL, reason="set PARITY_REAL_MYSQL=mysql://user:pw@host:port/db")
def test_mysql(tmp_path):
    (tmp_path / "reset.sql").write_text(SEED)
    spec = {"kind": "mysql", "url": MYSQL, "sql": "reset.sql"}
    reset(spec, tmp_path)
    query = resets.command(spec, "").replace("< reset.sql", "-N -e")
    sh(f"{query} \"INSERT INTO items VALUES ('junk')\"", tmp_path)
    reset(spec, tmp_path)
    assert sh(f"{query} 'SELECT name FROM items'", tmp_path) == "cup"


@pytest.mark.skipif(not DOCKER, reason="set PARITY_REAL_DOCKER=1")
def test_compose_recreates_service(tmp_path):
    (tmp_path / "compose.yaml").write_text(
        "services:\n  api:\n    image: busybox\n    command: sleep 300\n")
    sh("docker compose up -d api", tmp_path)
    up = subprocess.Popen(["python3", "-m", "http.server", "-b", "127.0.0.1", "8799"],
                          cwd=tmp_path, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        sh("docker compose exec -T api touch /tmp/dirty", tmp_path)
        reset({"kind": "compose", "service": "api", "wait": "http://127.0.0.1:8799"}, tmp_path)
        out = sh("docker compose exec -T api sh -c 'ls /tmp/dirty 2>/dev/null || echo clean'",
                 tmp_path)
        assert out == "clean"
    finally:
        up.kill()
        sh("docker compose down -t 0", tmp_path)
