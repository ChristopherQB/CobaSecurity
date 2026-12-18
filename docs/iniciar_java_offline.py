"""Inicia el JAR de asistencia usando el PostgreSQL local de Flask."""
import os
from pathlib import Path
import subprocess
from urllib.parse import quote

from dotenv import load_dotenv
from psycopg import Error

load_dotenv(Path(__file__).with_name('.env'))
import pg_store as store


def main():
    try:
        database = store.offline_database_config(os.environ.get('DATABASE_URL', ''))
    except (Error, ValueError):
        raise SystemExit('Revisa DATABASE_URL en docs/.env. Java necesita la misma base local que Flask.')
    name = quote(database['dbname'], safe='')
    env = os.environ | {
        'ATTENDANCE_JDBC_URL': f"jdbc:postgresql://127.0.0.1:{database['port']}/{name}",
        'ATTENDANCE_DB_USER': database['user'],
        'ATTENDANCE_DB_PASSWORD': database.get('password', ''),
        'ATTENDANCE_AUTH_API': 'http://127.0.0.1:5050',
        'ATTENDANCE_PORT': '5051',
        'ZENKAY_LOCAL_AUTH': 'true',
        'ZENKAY_LAN_ORIGIN': '',
        'SCHOOL_ID': store.SCHOOL_ID,
        'SCHOOL_TIMEZONE': store.LOCAL_TZ.key,
        'KIOSK_ALLOWED_ORIGINS': 'http://127.0.0.1:9002',
    }
    jar = Path(__file__).resolve().parents[1] / 'attendance-java/target/manual-attendance-0.1.0-SNAPSHOT.jar'
    return subprocess.call(['java', '-jar', str(jar)], env=env)


if __name__ == '__main__':
    raise SystemExit(main())
