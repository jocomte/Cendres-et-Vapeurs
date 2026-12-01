from datetime import date

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.session import Base, enable_sqlite_fk
import app.models as m


@pytest.fixture
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    enable_sqlite_fk(engine)
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


def make_user(db, email="a@x.org"):
    u = m.User(name="Ada", email=email, password_hash="h")
    db.add(u); db.commit()
    return u


def make_product(db):
    p = m.Product(name="Masque", category="Survie", base_price=48, current_price=48, previous_price=48, stock=5)
    db.add(p); db.commit()
    return p


def test_email_unique(db):
    make_user(db)
    db.add(m.User(name="Bis", email="a@x.org", password_hash="h"))
    with pytest.raises(IntegrityError):
        db.commit()


def test_invalid_role_rejected(db):
    db.add(m.User(name="X", email="x@x.org", password_hash="h", role="dieu"))
    with pytest.raises(IntegrityError):
        db.commit()


def test_one_vote_per_user_and_product(db):
    u, p = make_user(db), make_product(db)
    db.add(m.ProductVote(user_id=u.id, product_id=p.id)); db.commit()
    db.add(m.ProductVote(user_id=u.id, product_id=p.id))
    with pytest.raises(IntegrityError):
        db.commit()


def test_negative_stock_rejected(db):
    db.add(m.Product(name="X", category="c", base_price=1, current_price=1, previous_price=1, stock=-1))
    with pytest.raises(IntegrityError):
        db.commit()


def test_foreign_key_enforced(db):
    db.add(m.ShiftNote(user_id=999, day=date(2026, 2, 12), shift="matin", text="x"))
    with pytest.raises(IntegrityError):
        db.commit()


def test_one_note_per_user_day_shift(db):
    u = make_user(db)
    db.add(m.ShiftNote(user_id=u.id, day=date(2026, 2, 12), shift="matin", text="a")); db.commit()
    db.add(m.ShiftNote(user_id=u.id, day=date(2026, 2, 12), shift="matin", text="b"))
    with pytest.raises(IntegrityError):
        db.commit()


def test_user_with_orders_cannot_be_deleted(db):
    u = make_user(db)
    db.add(m.Order(number="FAC-2026-0001", user_id=u.id, subtotal=10, total=10)); db.commit()
    db.delete(u)
    with pytest.raises(IntegrityError):
        db.commit()


def test_deleting_user_cascades_to_otp_and_notes(db):
    from datetime import datetime
    u = make_user(db)
    db.add(m.OtpCode(user_id=u.id, code_hash="h", expires_at=datetime(2030, 1, 1)))
    db.add(m.ShiftNote(user_id=u.id, day=date(2026, 2, 1), shift="soir", text="x")); db.commit()
    db.delete(u); db.commit()
    assert db.query(m.OtpCode).count() == 0 and db.query(m.ShiftNote).count() == 0
