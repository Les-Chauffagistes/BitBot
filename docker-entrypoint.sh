#!/bin/sh
set -e

DB_PASSWORD=$(cat /run/secrets/db_password)
export DATABASE_URL="postgresql://$POSTGRES_USER:$DB_PASSWORD@$DB_HOST:5432/$DB_NAME"
prisma migrate deploy

exec "$@"
