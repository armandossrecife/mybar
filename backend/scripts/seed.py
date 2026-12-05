"""Carga inicial: tipo de sistema "Ingresso", Administrador e, opcionalmente, dados de demonstração.

Uso: python -m scripts.seed            (idempotente: só cria o que não existe)
     MYBAR_SEED_DEMO=true python -m scripts.seed
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import database
from app.core.config import get_settings
from app.domain.enums import Perfil
from app.models import CategoriaIngresso, ItemCardapio, TipoItem, Usuario
from app.services.usuarios import UsuarioService

DEMO_USUARIOS = [  # (código, nome, e-mail, perfil, senha, PIN)
    (10, "Garçom Demo", "garcom@mybar.local", Perfil.GARCOM, "Atende#2026", "2468"),
    (20, "Cozinha Demo", "cozinha@mybar.local", Perfil.COZINHA, "Panela#2026", "3579"),
    (30, "Balcão Demo", "balcao@mybar.local", Perfil.BALCAO, "Drinks#2026", "8642"),
]
DEMO_TIPOS = [  # (código, descrição, percentual bp, preparo na cozinha)
    (10, "Bebida", 1000, False),
    (20, "Comida", 1500, True),
    (30, "Sobremesa", 1000, True),
]
DEMO_ITENS = [  # (código, descrição, tipo, preço em centavos)
    (1001, "Refrigerante lata 350 ml", 10, 600),
    (1002, "Água mineral 500 ml", 10, 600),
    (1003, "Energético 250 ml", 10, 1600),
    (1004, "Cerveja long neck", 10, 1200),
    (1005, "Caipirinha de limão", 10, 2200),
    (1006, "Suco de caju 500 ml", 10, 1000),
    (2001, "Batata frita", 20, 2000),
    (2002, "Filé com fritas", 20, 6000),
    (2003, "Pastéis de carne (6 un.)", 20, 2800),
    (2004, "Isca de peixe", 20, 4500),
    (3001, "Petit gâteau", 30, 2400),
    (3002, "Sorvete de cajá", 30, 1400),
]
DEMO_CATEGORIAS = [("Inteira", 5000, True), ("Promocional", 3000, False), ("Cortesia", 0, False)]


def semear(db: Session, demo: bool) -> list[str]:
    cfg = get_settings()
    feito = []
    if db.scalar(select(TipoItem).where(TipoItem.sistema.is_(True))) is None:
        db.add(TipoItem(codigo=1, descricao="Ingresso", percentual_servico_bp=0, preparo_cozinha=False, sistema=True))
        db.commit()
        feito.append("tipo Ingresso")
    svc = UsuarioService(db)
    if db.scalar(select(Usuario).where(Usuario.perfil == Perfil.ADMIN)) is None:
        svc.criar(1, "Administrador", cfg.admin_email, Perfil.ADMIN, cfg.admin_senha, cfg.admin_pin, None)
        feito.append(f"administrador {cfg.admin_email}")
    if not demo:
        return feito
    for cod, nome, email, perfil, senha, pin in DEMO_USUARIOS:
        if svc.repo.por_codigo(cod) is None:
            svc.criar(cod, nome, email, perfil, senha, pin, None)
            feito.append(f"usuário {email}")
    tipos = {}
    for cod, desc, bp, coz in DEMO_TIPOS:
        t = db.scalar(select(TipoItem).where(TipoItem.codigo == cod))
        if t is None:
            t = TipoItem(codigo=cod, descricao=desc, percentual_servico_bp=bp, preparo_cozinha=coz)
            db.add(t)
            db.flush()
            feito.append(f"tipo {desc}")
        tipos[cod] = t.id
    for cod, desc, tipo, preco in DEMO_ITENS:
        if db.scalar(select(ItemCardapio).where(ItemCardapio.codigo == cod)) is None:
            db.add(ItemCardapio(codigo=cod, descricao=desc, tipo_id=tipos[tipo], preco_centavos=preco))
    for nome, valor, padrao in DEMO_CATEGORIAS:
        if db.scalar(select(CategoriaIngresso).where(CategoriaIngresso.nome == nome)) is None:
            db.add(CategoriaIngresso(nome=nome, valor_centavos=valor, padrao=padrao))
            feito.append(f"ingresso {nome}")
    db.commit()
    return feito


def main() -> None:
    cfg = get_settings()
    database.configurar(cfg.database_url)
    with database.SessionLocal() as db:
        feito = semear(db, cfg.seed_demo)
    print("seed:", ", ".join(feito) if feito else "nada a fazer")


if __name__ == "__main__":
    main()
