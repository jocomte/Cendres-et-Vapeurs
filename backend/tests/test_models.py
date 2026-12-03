"""Contraintes d'intégrité des modèles (miroir de database/mysql/schema.sql)."""
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy.exc import IntegrityError

import app.models as m


def make_product(db, name="Masque"):
    p = m.Product(name=name, category="Survie", base_price=48, price=48, previous_price=48, stock=5)
    db.add(p); db.commit()
    return p


def test_email_unique(db, make_user):
    make_user(email="a@zone-franche.org")
    db.add(m.User(display_name="Bis", email="a@zone-franche.org", password_hash="h"))
    with pytest.raises(IntegrityError):
        db.commit()


def test_unknown_role_rejected(db):
    db.add(m.User(display_name="X", email="x@zone-franche.org", password_hash="h", role_id=99))
    with pytest.raises(IntegrityError):
        db.commit()


def test_default_role_is_user(db):
    u = m.User(display_name="X", email="x@zone-franche.org", password_hash="h")
    db.add(u); db.commit()
    assert u.role.code == "user"


def test_one_like_per_user_and_product(db, make_user):
    uid, p = make_user(), make_product(db)
    db.add(m.ProductLike(user_id=uid, product_id=p.id)); db.commit()
    db.add(m.ProductLike(user_id=uid, product_id=p.id))
    with pytest.raises(IntegrityError):
        db.commit()


def test_product_name_unique(db):
    make_product(db, "Masque")
    db.add(m.Product(name="Masque", category="c", base_price=1, price=1, previous_price=1))
    with pytest.raises(IntegrityError):
        db.commit()


def test_negative_stock_rejected(db):
    db.add(m.Product(name="X", category="c", base_price=1, price=1, previous_price=1, stock=-1))
    with pytest.raises(IntegrityError):
        db.commit()


def test_discount_type_and_percent_limit(db):
    db.add(m.Discount(code="TROP", discount_type="percent", value=150))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    db.add(m.Discount(code="PCT", discount_type="pct", value=10))
    with pytest.raises(IntegrityError):
        db.commit()


def test_order_total_must_be_consistent(db, make_user):
    db.add(m.Order(user_id=make_user(), subtotal=10, discount_amount=2, total=10))
    with pytest.raises(IntegrityError):
        db.commit()


def test_order_defaults_to_cart(db, make_user):
    o = m.Order(user_id=make_user())
    db.add(o); db.commit()
    assert o.status == "cart" and o.number is None


def test_foreign_key_enforced(db):
    db.add(m.ShiftNote(user_id=999, note_date=date(2026, 2, 12), shift="matin", content="x"))
    with pytest.raises(IntegrityError):
        db.commit()


def test_one_note_per_user_day_shift(db, make_user):
    uid = make_user()
    db.add(m.ShiftNote(user_id=uid, note_date=date(2026, 2, 12), shift="matin", content="a")); db.commit()
    db.add(m.ShiftNote(user_id=uid, note_date=date(2026, 2, 12), shift="matin", content="b"))
    with pytest.raises(IntegrityError):
        db.commit()


def test_event_type_valid(db):
    db.add(m.ColonyEvent(event_type="fete", title="x", event_date=date(2026, 2, 1), event_time=datetime(2026, 2, 1, 7).time()))
    with pytest.raises(IntegrityError):
        db.commit()


def test_user_with_orders_cannot_be_deleted(db, make_user):
    uid = make_user()
    db.add(m.Order(number="FAC-2026-0001", user_id=uid, subtotal=10, total=10, status="paid")); db.commit()
    db.delete(db.get(m.User, uid))
    with pytest.raises(IntegrityError):
        db.commit()


def test_deleting_user_cascades_to_2fa_and_notes(db, make_user):
    uid = make_user()
    now = datetime(2026, 2, 1, 8, 0)
    db.add(m.TwoFactorSession(user_id=uid, code_hash="h", created_at=now, expires_at=now + timedelta(minutes=5)))
    db.add(m.ShiftNote(user_id=uid, note_date=date(2026, 2, 1), shift="soir", content="x")); db.commit()
    db.delete(db.get(m.User, uid)); db.commit()
    assert db.query(m.TwoFactorSession).count() == 0 and db.query(m.ShiftNote).count() == 0


def test_2fa_attempts_capped(db, make_user):
    now = datetime(2026, 2, 1, 8, 0)
    db.add(m.TwoFactorSession(user_id=make_user(), code_hash="h", attempts=6,
                              created_at=now, expires_at=now + timedelta(minutes=5)))
    with pytest.raises(IntegrityError):
        db.commit()
