#!/bin/bash
# Ejecuta los scripts de esquema y los datos iniciales en orden.
# Uso: DB_HOST=localhost DB_USER=sa DB_PASSWORD=... ./init.sh
set -euo pipefail

SQLCMD="${SQLCMD:-/opt/mssql-tools18/bin/sqlcmd}"
CARPETA="$(cd "$(dirname "$0")" && pwd)"

for script in "$CARPETA"/schema/*.sql "$CARPETA"/seeds/*.sql; do
    echo "Ejecutando $(basename "$script")"
    "$SQLCMD" -C -b -I -S "${DB_HOST:-localhost},${DB_PORT:-1433}" -U "${DB_USER:-sa}" \
        -P "$DB_PASSWORD" -i "$script"
done
echo "Base de datos lista."
