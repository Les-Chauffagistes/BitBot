-- Passe d'une ligne par envoi à une ligne unique servant de verrou d'envoi.
DROP TABLE "best_diff_message";

-- CreateTable
CREATE TABLE "best_diff_message" (
    "id" TEXT NOT NULL DEFAULT 'best_diff',
    "sent_at" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "best_diff_message_pkey" PRIMARY KEY ("id")
);

-- Ligne initiale : date ancienne pour que le premier envoi passe.
INSERT INTO "best_diff_message" ("id", "sent_at") VALUES ('best_diff', '1970-01-01 00:00:00');
