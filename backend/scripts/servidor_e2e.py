"""Sobe a API com um banco SQLite novo e dados de demonstração, para os testes ponta a ponta do frontend.

Uso: python scripts/servidor_e2e.py [--porta 8001]
O banco fica numa pasta temporária e é descartado ao encerrar.
"""

import argparse
import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--porta", type=int, default=8001)
    args = ap.parse_args()
    pasta = tempfile.mkdtemp(prefix="mybar-e2e-")
    os.environ.update(
        {
            "MYBAR_DATABASE_URL": f"sqlite:///{Path(pasta) / 'e2e.db'}",
            "MYBAR_STORAGE_DIR": str(Path(pasta) / "storage"),
            "MYBAR_JWT_SECRET": "segredo-dos-testes-e2e-com-mais-de-32-caracteres",
            "MYBAR_RATE_LIMIT_ENABLED": "false",
            "MYBAR_SEED_DEMO": "true",
        }
    )
    os.chdir(RAIZ)

    from alembic import command
    from alembic.config import Config

    cfg = Config(str(RAIZ / "alembic.ini"))
    cfg.attributes["configurar_logs"] = False
    command.upgrade(cfg, "head")

    from scripts.seed import main as semear

    semear()

    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=args.porta, log_level="warning")


if __name__ == "__main__":
    main()
