"""Vitrine et votes « Pression populaire » (issue #10).

  GET    /api/products            → catalogue trié par nombre de likes (Invité)
  GET    /api/products/{id}       → détail d'un produit (Invité)
  POST   /api/products/{id}/like  → ajoute mon vote (Utilisateur+)
  DELETE /api/products/{id}/like  → retire mon vote (Utilisateur+)
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.deps import get_current_user_optional, require_role
from app.core.roles import Role
from app.db.session import get_db
from app.models import Product, ProductLike, User

router = APIRouter(prefix="/api/products", tags=["products"])


def active_product(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None or not product.is_active:
        raise HTTPException(404, "Produit introuvable.")
    return product


def product_out(p: Product, likes: int, liked: bool) -> dict:
    return {"id": p.id, "name": p.name, "category": p.category, "description": p.description,
            "base_price": float(p.base_price), "price": float(p.price), "previous_price": float(p.previous_price),
            "stock": p.stock, "likes": likes, "liked": liked}


def product_detail(db: Session, product: Product, user: User | None) -> dict:
    likes = db.scalar(select(func.count()).select_from(ProductLike).where(ProductLike.product_id == product.id))
    liked = user is not None and db.get(ProductLike, (user.id, product.id)) is not None
    return product_out(product, likes, liked)


@router.get("")
def list_products(user: User | None = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    likes = func.count(ProductLike.user_id)
    rows = db.execute(select(Product, likes).outerjoin(ProductLike, ProductLike.product_id == Product.id)
                      .where(Product.is_active.is_(True)).group_by(Product.id)
                      .order_by(likes.desc(), Product.id)).all()
    mine = set(db.scalars(select(ProductLike.product_id).where(ProductLike.user_id == user.id))) if user else set()
    return [product_out(p, count, p.id in mine) for p, count in rows]


@router.get("/{product_id}")
def get_product(product_id: int, user: User | None = Depends(get_current_user_optional),
                db: Session = Depends(get_db)):
    return product_detail(db, active_product(db, product_id), user)


@router.post("/{product_id}/like")
def like_product(product_id: int, user: User = Depends(require_role(Role.USER)), db: Session = Depends(get_db)):
    product = active_product(db, product_id)
    if db.get(ProductLike, (user.id, product.id)) is None:
        db.add(ProductLike(user_id=user.id, product_id=product.id))
        try:
            db.commit()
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
