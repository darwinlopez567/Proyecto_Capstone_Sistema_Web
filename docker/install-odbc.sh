#!/bin/sh
# Instala el driver ODBC 18 de Microsoft para conectarse a SQL Server.
set -e
apt-get update
apt-get install -y --no-install-recommends curl gnupg ca-certificates
curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --batch --yes --dearmor -o /usr/share/keyrings/microsoft-prod.gpg
. /etc/os-release
curl -fsSL "https://packages.microsoft.com/config/debian/${VERSION_ID}/prod.list" > /etc/apt/sources.list.d/mssql-release.list
apt-get update
ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 unixodbc
apt-get purge -y gnupg && apt-get autoremove -y
rm -rf /var/lib/apt/lists/*
