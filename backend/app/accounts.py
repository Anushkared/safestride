import hashlib
import re
import secrets
from datetime import timedelta

from flask import g, session
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from .models import Account, AccountSession, db, utc
from .validation import ApiError


_DUMMY_HASH = generate_password_hash(secrets.token_urlsafe(32))


def token_hash(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def load_account():
    g.account = None
    g.data_scope = session["sid"]
    if token := session.get("account_token"):
        row = db.session.get(AccountSession, token_hash(token))
        if row and row.expires_at > utc():
            g.account = row.account
            g.data_scope = row.account.data_scope
        else:
            session.pop("account_token", None)


def credentials(data, creating=False):
    email = data.get("email")
    password = data.get("password")
    email = email.strip().lower() if isinstance(email, str) else ""
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ApiError("INVALID_EMAIL", "Enter a valid email address.")
    minimum = 10 if creating else 1
    if not isinstance(password, str) or not minimum <= len(password) <= 128:
        message = "Use a password between 10 and 128 characters." if creating else "Enter your password."
        raise ApiError("INVALID_PASSWORD", message)
    if any(0xD800 <= ord(character) <= 0xDFFF for character in email + password):
        raise ApiError("INVALID_INPUT", "Enter a valid email address and password.")
    return email, password


def create_account(data):
    email, password = credentials(data, creating=True)
    account = Account(email=email, password_hash=generate_password_hash(password), data_scope=secrets.token_urlsafe(32))
    db.session.add(account)
    try:
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        raise ApiError("ACCOUNT_UNAVAILABLE", "Could not create this account. If you already have an account, sign in.", 409) from None
    return sign_in(account)


def authenticate(data):
    email, password = credentials(data)
    account = Account.query.filter_by(email=email).first()
    valid = check_password_hash(account.password_hash if account else _DUMMY_HASH, password)
    if not account or not valid:
        raise ApiError("INVALID_CREDENTIALS", "The email or password is incorrect.", 401)
    return sign_in(account)


def sign_in(account):
    if previous := session.get("account_token"):
        AccountSession.query.filter_by(token_hash=token_hash(previous)).delete()
    now = utc()
    AccountSession.query.filter(AccountSession.expires_at <= now).delete()
    token = secrets.token_urlsafe(32)
    email = account.email
    db.session.add(AccountSession(token_hash=token_hash(token), account_id=account.id,
                                  expires_at=now + timedelta(days=7)))
    db.session.commit()
    session["account_token"] = token
    return {"email": email}


def sign_out():
    if token := session.get("account_token"):
        AccountSession.query.filter_by(token_hash=token_hash(token)).delete()
        db.session.commit()
        session.pop("account_token", None)
