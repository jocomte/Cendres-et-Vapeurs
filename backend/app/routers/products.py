"""Vitrine, votes « Pression populaire » (#10) et bourse du cuivre.

  GET    /api/products            → catalogue trié par nombre de likes (Invité) ; l'offre fait dériver les cours
  GET    /api/products/{id}       → détail (Invité) ; la consultation fait monter le cours de 1 à 4 %
                                     (une hausse par IP et par produit toutes les 10 min, 120 fiches/min par IP)
  POST   /api/products/{id}/like  → ajoute mon vote (Utilisateur+)   → produit avec {likes, liked}
  DELETE /api/products/{id}/like  → retire mon vote (Utilisateur+)   → produit avec {likes, liked}
  POST   /api/products            → crée un produit (Éditeur+)
  PATCH  /api/products/{id}       → stock, cours, description… (Éditeur+)
  DELETE /api/products/{id}       → retire le produit de la vitrine (Éditeur+, archivage : les factures restent)
"""
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import ratelimit as rl
from app.core.deps import get_current_user_optional, require_role
from app.core.roles import Role
from app.db.session import get_db
from app.models import Product, ProductLike, User
from app.services import journal, pricing, shop
from app.services.shop import money

router = APIRouter(prefix="/api/products", tags=["products"])


class ProductIn(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    category: str = Field(min_length=1, max_length=50)
    description: str = Field(default="", max_length=5000)
    base_price: Decimal = Field(gt=0, le=1_000_000)
    stock: int = Field(default=0, ge=0, le=1_000_000)


class ProductPatch(BaseModel):
    """Tous les champs sont facultatifs. `price` fixe le cours (ex. « retour au cours de base »)."""
    name: str | None = Field(default=None, min_length=2, max_length=150)
    category: str | None = Field(default=None, min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=5000)
    base_price: Decimal | None = Field(default=None, gt=0, le=1_000_000)
    price: Decimal | None = Field(default=None, gt=0, le=1_000_000)
    stock: int | None = Field(default=None, ge=0, le=1_000_000)


def active_product(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None or not product.is_active:
        raise HTTPException(404, "produit introuvable.")
    return product


def product_out(p: Product, likes: int, liked: bool) -> dict:
    return {"id": p.id, "name": p.name, "category": p.category, "description": p.description,
            "base_price": float(p.base_price), "price": float(p.price), "previous_price": float(p.previous_price),
            "stock": p.stock, "likes": likes, "liked": liked}


def product_detail(db: Session, product: Product, user: User | None) -> dict:
    likes = db.scalar(select(func.count()).select_from(ProductLike).where(ProductLike.product_id == product.id))
    liked = user is not None and db.get(ProductLike, (user.id, product.id)) is not None
    return product_out(product, likes, liked)


def _name_taken(db: Session, name: str, exclude_id: int | None = None) -> bool:
    query = select(Product.id).where(func.lower(Product.name) == name.strip().lower())
    if exclude_id is not None:
        query = query.where(Product.id != exclude_id)
    return db.scalar(query) is not None


# ---------------------------------------------------------------- lecture (Invité)
@router.get("")
def list_products(user: User | None = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    pricing.market_drift(db)
    shop.expire_stale_barters(db)  # stock des trocs abandonnés depuis 48 h remis en vente
    likes = func.count(ProductLike.user_id)
    rows = db.execute(select(Product, likes).outerjoin(ProductLike, ProductLike.product_id == Product.id)
                      .where(Product.is_active.is_(True)).group_by(Product.id)
                      .order_by(likes.desc(), Product.name)).all()
    mine = set(db.scalars(select(ProductLike.product_id).where(ProductLike.user_id == user.id))) if user else set()
    return [product_out(p, count, p.id in mine) for p, count in rows]


@router.get("/{product_id}")
def view_product(product_id: int, request: Request, user: User | None = Depends(get_current_user_optional),
                 db: Session = Depends(get_db)):
    """La consultation fait monter le cours (+1 à 4 %), inscrit dans price_history.
    Rafraîchir la fiche en boucle ne fait pas flamber le cours : une seule hausse par visiteur et par produit
    toutes les 10 minutes (sinon ~600 requêtes suffiraient à dépasser la colonne DECIMAL(10,2))."""
    ip = rl.client_ip(request)
    rl.enforce(rl.PRODUCT_VIEW_IP, ip, "trop de consultations")
    product = active_product(db, product_id)
    if not rl.limiter.hit(rl.PRICE_BUMP, f"{ip}:{product.id}"):
        pricing.bump(db, product, pricing.view_rise(), "view")
        db.commit()
    return product_detail(db, product, user)


# ---------------------------------------------------------------- votes (Utilisateur+)
@router.post("/{product_id}/like")
def like_product(product_id: int, user: User = Depends(require_role(Role.USER)), db: Session = Depends(get_db)):
    product = active_product(db, product_id)
    if db.get(ProductLike, (user.id, product.id)) is None:
        db.add(ProductLike(user_id=user.id, product_id=product.id))
        try:
            db.commit()
            # Une ligne de journal par vote et par jour : retirer / remettre son vote en boucle ne remplit rien
            if not rl.limiter.hit(rl.LIKE_JOURNAL, f"{user.id}:{product.id}"):
                journal.log(user.display_name, f"a voté pour « {product.name} ».", "info", user.id)
        except IntegrityError:  # double clic : l'autre requête a déjà enregistré le vote
            db.rollback()
    return product_detail(db, product, user)


@router.delete("/{product_id}/like")
def unlike_product(product_id: int, user: User = Depends(require_role(Role.USER)), db: Session = Depends(get_db)):
    product = active_product(db, product_id)
    like = db.get(ProductLike, (user.id, product.id))
    if like is not None:
        db.delete(like)
        db.commit()
    return product_detail(db, product, user)


# ---------------------------------------------------------------- catalogue (Éditeur+)
@router.post("", status_code=201)
def create_product(body: ProductIn, editor: User = Depends(require_role(Role.EDITOR)),
                   db: Session = Depends(get_db)):
    if _name_taken(db, body.name):
        raise HTTPException(409, "un produit porte déjà ce nom.")
    price = money(body.base_price)
    product = Product(name=body.name.strip(), category=body.category.strip(), description=body.description.strip(),
                      base_price=price, price=price, previous_price=price, stock=body.stock, created_by=editor.id)
    db.add(product)
    db.flush()
    pricing.set_price(db, product, price, "init", old=price)
    db.commit()
    journal.log(editor.display_name, f"a mis en vitrine « {product.name} ».", "ok", editor.id)
    return product_detail(db, product, editor)


@router.patch("/{product_id}")
def update_product(product_id: int, body: ProductPatch, editor: User = Depends(require_role(Role.EDITOR)),
                   db: Session = Depends(get_db)):
    """Réapprovisionner (stock), fixer le cours (price, inscrit en 'manual'), corriger la fiche."""
    product = active_product(db, product_id)
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    if "name" in changes:
        if _name_taken(db, changes["name"], exclude_id=product.id):
            raise HTTPException(409, "un produit porte déjà ce nom.")
        product.name = changes["name"].strip()
    for field in ("category", "description"):
        if field in changes:
            setattr(product, field, changes[field].strip())
    if "base_price" in changes:
        product.base_price = money(changes["base_price"])
    if "price" in changes:
        pricing.set_price(db, product, money(changes["price"]), "manual")
    if "stock" in changes:
        product.stock = changes["stock"]
    db.commit()
    if "stock" in changes:
        journal.log(editor.display_name, f"a réapprovisionné « {product.name} » (stock {product.stock}).", "ok",
                    editor.id)
    return product_detail(db, product, editor)


@router.delete("/{product_id}", status_code=204)
def archive_product(product_id: int, editor: User = Depends(require_role(Role.EDITOR)),
                    db: Session = Depends(get_db)):
    """Retrait de la vitrine (is_active = FALSE) : les commandes passées gardent leurs lignes."""
    product = active_product(db, product_id)
    product.is_active = False
    db.commit()
    journal.log(editor.display_name, f"a retiré « {product.name} » de la vitrine.", "info", editor.id)
    return Response(status_code=204)
