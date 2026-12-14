"""Restablece el acceso de las cuentas de demostración a los valores de .env.

Uso: docker compose exec app python -m reset_demo_access
Solo toca al administrador y a la alumna de demostración; el resto de datos se conserva.
"""
import os
from db import password, transaction
from security import check


def reset_demo_access(d):
    check(os.getenv('DEMO_DATA', '1').lower() not in ('0', 'false', 'no'), 'Activa DEMO_DATA para restablecer las cuentas de demostración.')
    done = []
    for role in ('admin', 'student'):
        email = os.environ[role.upper() + '_EMAIL'].strip().lower()
        secret = os.environ[role.upper() + '_PASSWORD']
        user = d.one('SELECT id,role FROM users WHERE email=?', (email,))
        if not user and role == 'student':
            # La alumna inicial se reconoce por su DNI de demostración aunque se haya cambiado su correo.
            user = d.one("SELECT id,role FROM users WHERE role='student' AND dni='00000000T'")
            if user: d.run('UPDATE users SET email=? WHERE id=?', (email, user['id']))
        check(user and user['role'] == role, 'No se ha encontrado la cuenta de demostración ' + email + '.')
        d.run('UPDATE users SET password=?,first_access=? WHERE id=?', (password(secret), int(role == 'student'), user['id']))
        d.run('DELETE FROM sessions WHERE uid=?', (user['id'],))
        d.run('DELETE FROM resets WHERE uid=?', (user['id'],))
        done.append(email)
    d.run('DELETE FROM limits')  # Quita los bloqueos por intentos fallidos.
    return done


if __name__ == '__main__':
    with transaction() as d:
        for email in reset_demo_access(d):
            print('Acceso restablecido:', email)
