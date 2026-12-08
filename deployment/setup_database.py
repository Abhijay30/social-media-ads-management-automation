"""Create a private configuration and provision the selected local database."""

import argparse
import os
import re
import secrets
import shutil
import subprocess
import tempfile
from pathlib import Path

import psycopg
from cryptography.fernet import Fernet
from dotenv import dotenv_values, set_key


def postgres_bin():
    override = os.getenv("POSTGRES_BIN")
    pg_ctl = shutil.which("pg_ctl")
    candidates = [Path(override)] if override else [
        Path("/opt/homebrew/opt/postgresql@16/bin"),
        Path("/usr/local/opt/postgresql@16/bin"),
        Path("/usr/lib/postgresql/16/bin"),
        *([Path(pg_ctl).parent] if pg_ctl else []),
    ]
    for directory in candidates:
        ctl = directory / "pg_ctl"
        if ctl.is_file() and (directory / "initdb").is_file():
            version = subprocess.check_output([ctl, "--version"], text=True)
            if re.search(r"\b16\.\d+", version):
                return directory
    return None


def get_port(key, default):
    value = os.getenv(key, default)
    if not value.isdecimal() or not 1 <= int(value) <= 65535:
        raise SystemExit(f"{key} must be a port from 1 to 65535.")
    return int(value)


def create_environment(path, mode):
    app_port = get_port("APP_PORT", "4173")
    db_port = get_port("POSTROOM_DB_PORT", "55432")
    password = secrets.token_hex(32)
    updates = {
        "DATABASE_URL": f"postgresql://postroom:{password}@127.0.0.1:{db_port}/postroom",
        "APP_SECRET_KEY": secrets.token_hex(32),
        "TOKEN_ENCRYPTION_KEY": Fernet.generate_key().decode(),
        "APP_ORIGIN": f"http://127.0.0.1:{app_port}",
        "APP_PORT": str(app_port),
        "POSTROOM_DB_PORT": str(db_port),
        "POSTROOM_DB_PASSWORD": password,
        "TWOBYTE_DB_MODE": mode,
    }
    with path.open("x") as env:
        os.chmod(path, 0o600)
        env.write(Path(".env.example").read_text())
    for key, value in updates.items():
        set_key(path, key, value, quote_mode="auto")


def start_native(config, binary):
    if binary is None:
        raise SystemExit("Install PostgreSQL 16 server binaries or set POSTGRES_BIN.")
    cluster = Path(".local/postgres")
    if not (cluster / "PG_VERSION").is_file():
        password = config.get("POSTROOM_DB_PASSWORD")
        if not password:
            raise SystemExit("The new native database needs POSTROOM_DB_PASSWORD in .env.")
        with tempfile.NamedTemporaryFile(mode="w") as password_file:
            password_file.write(password + "\n")
            password_file.flush()
            subprocess.run([
                binary / "initdb", "-D", cluster, "-U", "postroom",
                "--auth=scram-sha-256", "--pwfile=" + password_file.name, "--locale=C", "--encoding=UTF8",
            ], check=True)
    control = [binary / "pg_ctl", "-D", cluster]
    if subprocess.run([*control, "status"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
        port = int(config["POSTROOM_DB_PORT"])
        subprocess.run([
            *control, "-l", ".local/postgres.log",
            "-o", f"-h 127.0.0.1 -p {port} -c unix_socket_directories='' -c shared_buffers=32MB",
            "-w", "start",
        ], check=True)
    with psycopg.connect(config["DATABASE_URL"], dbname="postgres", autocommit=True) as conn:
        if not conn.execute("SELECT 1 FROM pg_database WHERE datname='postroom'").fetchone():
            conn.execute("CREATE DATABASE postroom")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["auto", "native", "docker", "external"])
    args = parser.parse_args()
    env = Path(".env")
    binary = postgres_bin()
    if not env.exists():
        mode = args.mode
        if mode == "auto":
            mode = "native" if binary is not None else "docker"
        if mode == "external":
            raise SystemExit("Create .env from .env.example and configure the external database first.")
        if mode == "native" and binary is None:
            raise SystemExit("Install PostgreSQL 16 server binaries or select --db docker.")
        if mode == "docker" and shutil.which("docker") is None:
            raise SystemExit("Install PostgreSQL 16 server binaries or Docker with Compose.")
        create_environment(env, mode)
    config = dotenv_values(env)
    mode = config.get("TWOBYTE_DB_MODE", "external")
    if args.mode != "auto" and mode != args.mode:
        raise SystemExit(f"The existing .env configures a {mode} database. Use --db auto or that same mode.")
    for key in ("DATABASE_URL", "APP_SECRET_KEY", "TOKEN_ENCRYPTION_KEY"):
        if not config.get(key):
            raise SystemExit(f"Fill in {key} in .env before running setup.")
    if mode == "native":
        start_native(config, binary)
    elif mode == "docker":
        subprocess.run(["docker", "compose", "up", "-d", "--wait", "postgres"], check=True)
    elif mode != "external":
        raise SystemExit("TWOBYTE_DB_MODE must be native, docker, or external.")
    try:
        with psycopg.connect(config["DATABASE_URL"], connect_timeout=5) as conn:
            conn.execute("SELECT 1")
    except psycopg.Error:
        raise SystemExit("Could not connect to PostgreSQL. Check the database service, port, and .env.") from None
    print(f"PostgreSQL is ready ({mode}).")


if __name__ == "__main__":
    main()
