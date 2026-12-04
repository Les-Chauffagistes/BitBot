#!/bin/sh
# Entrypoint commun aux services Python : lit les secrets Swarm (/run/secrets), construit
# les variables d'environnement dérivées, puis remplace le shell par la commande (CMD)
# pour que l'application soit PID 1 et reçoive le SIGTERM de `docker stop`.
set -eu

DB_PASSWORD=$(cat /run/secrets/db_password)
export DATABASE_URL="postgresql://${DB_USER}:${DB_PASSWORD}@${DB_HOST}:5432/${DB_NAME}"
# token et api_key sont lus directement depuis /run/secrets par pydantic-settings (secrets_dir)

until prisma migrate deploy; do
  echo "DB pas prête, nouvel essai dans 2s..."
  sleep 2
done

exec "$@"
