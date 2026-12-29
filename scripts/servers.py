"""Run only the two private, loopback-only servers in this project's .local folder."""
from pathlib import Path
import os
import secrets
import socket
import subprocess
import sys
import time

import psycopg
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure

LOCAL = Path(__file__).resolve().parents[1] / ".local"
BIN = LOCAL / "bin" / "pgsql" / "bin"
PG = LOCAL / "pgdata"
MONGO = LOCAL / "mongodata"
PW = LOCAL / "pg_password"
HOST = "127.0.0.1"
PG_PORT, MONGO_PORT = 55439, 27039


def run_pg(program, *args, check=True):
    return subprocess.run([BIN / (program + ".exe"), *args], check=check,
                          creationflags=subprocess.CREATE_NO_WINDOW).returncode


def busy(port):
    with socket.socket() as sock:
        sock.settimeout(0.4)
        return sock.connect_ex((HOST, port)) == 0


def check_mongo(client):
    # Never stop a process based on its port alone. Match the data directory too.
    config = client.admin.command("getCmdLineOpts")["parsed"]
    if Path(config["storage"]["dbPath"]).resolve() != MONGO.resolve():
        raise RuntimeError("Another MongoDB owns this port.")


def start():
    if not (PG / "PG_VERSION").exists():
        if busy(PG_PORT):
            raise RuntimeError("Private PostgreSQL port already in use.")
        if not PW.exists():
            PW.write_text(secrets.token_hex(24), encoding="ascii")
        # SCRAM means another local program cannot log in without our random password.
        run_pg("initdb", "-D", PG, "-U", "sim", "-A", "scram-sha-256",
               "--pwfile", PW, "--locale=C", "-E", "UTF8")
    if run_pg("pg_ctl", "status", "-D", PG, check=False):
        if busy(PG_PORT):
            raise RuntimeError("Another process owns the PostgreSQL port.")
        run_pg("pg_ctl", "start", "-w", "-D", PG, "-l", LOCAL / "postgres.log",
               "-o", f"-h {HOST} -p {PG_PORT} -c timezone=Asia/Kolkata")
    with psycopg.connect(host=HOST, port=PG_PORT, dbname="postgres", user="sim",
                         password=PW.read_text(), autocommit=True) as db:
        if not db.execute("SELECT 1 FROM pg_database WHERE datname='shramii'").fetchone():
            db.execute("CREATE DATABASE shramii")

    MONGO.mkdir(exist_ok=True)
    if not busy(MONGO_PORT):
        exe = next((LOCAL / "bin").glob("mongodb*/bin/mongod.exe"))
        # No Windows service. Mongo has no authentication here, so keep only synthetic data.
        with (LOCAL / "mongo-start.log").open("ab") as log:
            proc = subprocess.Popen(
                [exe, "--dbpath", MONGO, "--logpath", LOCAL / "mongo.log", "--logappend",
                 "--bind_ip", HOST, "--port", str(MONGO_PORT), "--wiredTigerCacheSizeGB", "0.25",
                 "--setParameter", "diagnosticDataCollectionEnabled=false"],
                creationflags=subprocess.CREATE_NO_WINDOW, stdin=subprocess.DEVNULL,
                stdout=log, stderr=log)
        for _ in range(120):
            if busy(MONGO_PORT):
                break
            if proc.poll() is not None:
                raise RuntimeError("MongoDB failed. See .local/mongo-start.log and mongo.log")
            time.sleep(0.5)
    with MongoClient(HOST, MONGO_PORT, serverSelectionTimeoutMS=10000) as client:
        check_mongo(client)
    print("Local servers ready on 127.0.0.1 ports 55439 and 27039.")


def stop():
    if busy(MONGO_PORT):
        with MongoClient(HOST, MONGO_PORT, serverSelectionTimeoutMS=3000) as client:
            check_mongo(client)
            try:
                client.admin.command("shutdown", force=True)
            except ConnectionFailure:
                pass  # A clean shutdown closes our socket before it can reply.
        for _ in range(60):
            if not busy(MONGO_PORT):
                break
            time.sleep(0.5)
        if busy(MONGO_PORT):
            raise RuntimeError("MongoDB still listening.")
    if (PG / "PG_VERSION").exists() and not run_pg("pg_ctl", "status", "-D", PG, check=False):
        run_pg("pg_ctl", "stop", "-w", "-D", PG, "-m", "fast")
    print("Local servers stopped. Data stays in .local.")


if __name__ == "__main__":
    if sys.argv[1:] not in (["start"], ["stop"]):
        sys.exit("Use python scripts/servers.py start or stop")
    os.chdir(LOCAL)
    {"start": start, "stop": stop}[sys.argv[1]]()
