# Genera contraseñas temporales que cumplen las reglas de contraseña segura.

import secrets
import string

SYMBOLS = "#$%*+-=?@"


def generate_temporary_password(length: int = 12) -> str:
    pools = [string.ascii_uppercase, string.ascii_lowercase, string.digits, SYMBOLS]
    chars = [secrets.choice(pool) for pool in pools]
    everything = "".join(pools)
    chars += [secrets.choice(everything) for _ in range(length - len(chars))]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)
