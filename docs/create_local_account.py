"""Alta manual de un usuario para el modo local del plantel."""
import argparse
from getpass import getpass
from pathlib import Path
import re
import uuid

from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

load_dotenv(Path(__file__).with_name('.env'))
import pg_store as store


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('username')
    parser.add_argument('role', choices=['admin', 'staff'])
    args = parser.parse_args()
    username = args.username.strip().lower()
    if not re.fullmatch(r'[a-z0-9][a-z0-9._@+-]{2,127}', username):
        parser.error('Usuario inválido. Usa de 3 a 128 caracteres sin espacios.')
    password = getpass('Contraseña local: ')
    if not 14 <= len(password) <= 128 or password != getpass('Confirma la contraseña: '):
        parser.error('Las contraseñas deben coincidir y tener entre 14 y 128 caracteres.')
    password_hash = generate_password_hash(password, method='scrypt:32768:8:3')
    with store.transaction() as con:
        row = con.execute("""SELECT a.uid,u.school_id FROM local_accounts a JOIN users u ON u.uid=a.uid
            WHERE a.username=%s FOR UPDATE OF a,u""", (username,)).fetchone()
        if row:
            if row['school_id'] != store.SCHOOL_ID:
                parser.error('El usuario pertenece a otro plantel.')
            uid = row['uid']
            con.execute('UPDATE users SET role=%s,active=true,updated_at=now() WHERE uid=%s', (args.role, uid))
            con.execute('UPDATE local_accounts SET password_hash=%s WHERE uid=%s', (password_hash, uid))
            con.execute('DELETE FROM local_sessions WHERE uid=%s', (uid,))
        else:
            uid = 'local-' + str(uuid.uuid4())
            con.execute('INSERT INTO users(uid,school_id,role) VALUES (%s,%s,%s)', (uid, store.SCHOOL_ID, args.role))
            con.execute('INSERT INTO local_accounts(uid,username,password_hash) VALUES (%s,%s,%s)', (uid, username, password_hash))
    print(f'Cuenta local lista para {store.SCHOOL_ID}: {username} ({args.role})')


if __name__ == '__main__':
    main()
