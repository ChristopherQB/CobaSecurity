"""Diagnóstico de conexión PostgreSQL sin imprimir credenciales."""
import argparse
from pathlib import Path

from dotenv import load_dotenv
from psycopg import Error

load_dotenv(Path(__file__).with_name('.env'))
import pg_store as store


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sin-lector', action='store_true', help='Omite la verificación de la clave biométrica.')
    args = parser.parse_args()

    try:
        with store.connection() as db:
            db.execute('SELECT 1 FROM students LIMIT 0')
            db.execute('SELECT 1 FROM attendance LIMIT 0')
            db.execute('SELECT 1 FROM settings LIMIT 0')
            db.execute('SELECT next_attempt_at, claim_id, claim_until FROM email_outbox LIMIT 0')
            db.execute('SELECT 1 FROM local_accounts LIMIT 0')
            db.execute('SELECT 1 FROM local_sessions LIMIT 0')
    except (Error, RuntimeError, ValueError):
        parser.exit(1, 'PostgreSQL no está listo. Revisa DATABASE_URL, permisos y el esquema de operación local.\n')

    if not args.sin_lector:
        try:
            store.cipher()
        except (RuntimeError, ValueError):
            parser.exit(1, 'Configura BIOMETRIC_FERNET_KEY antes de iniciar el lector.\n')

    print('PostgreSQL listo para iniciar.')


if __name__ == '__main__':
    main()
