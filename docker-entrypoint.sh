#!/bin/sh
set -eu

DB_PASSWORD=$(cat /run/secrets/db_password)
export DATABASE_URL="postgresql://$DB_USER:$DB_PASSWORD@$DB_HOST:5432/$DB_NAME"
prisma migrate deploy

exec "$@"
