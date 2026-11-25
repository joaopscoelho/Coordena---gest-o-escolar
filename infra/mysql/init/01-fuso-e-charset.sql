-- O banco guarda tudo em UTC; a conversao para America/Sao_Paulo e feita na
-- aplicacao (ver apps/api/app/core/tempo.py).
ALTER DATABASE coordena CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
