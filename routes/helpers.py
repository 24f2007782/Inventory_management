from datetime import datetime
from functools import wraps
from urllib.parse import urlparse

from flask import flash, redirect, request, url_for
from flask_login import current_user, login_required

from extensions import db
from models import StockMovement, ist_now


def roles_required(*roles):
    """Require authentication and membership in one of the allowed roles."""
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role not in roles:
                flash("You do not have permission to perform this action.", "error")
                return redirect(url_for("dashboard.index"))
            return view_func(*args, **kwargs)
        return wrapped
    return decorator


def parse_int(raw_value, default=0, min_value=None):
    try:
        value = int(str(raw_value).strip())
    except (TypeError, ValueError):
        return None if min_value is not None else default
    if min_value is not None and value < min_value:
        return None
    return value


def parse_float(raw_value, default=0.0, min_value=None):
    try:
        value = float(str(raw_value).strip())
    except (TypeError, ValueError):
        return None if min_value is not None else default
    if min_value is not None and value < min_value:
        return None
    return value


def parse_date(raw_value):
    try:
        return datetime.strptime(str(raw_value).strip(), "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def log_stock_movement(product, movement_type, delta, reference=""):
    username = current_user.username if current_user and current_user.is_authenticated else "system"
    user_id = current_user.id if current_user and current_user.is_authenticated else None
    label = f"{product.name} ({product.potency} / {product.pack_size})"
    db.session.add(
        StockMovement(
            product_id=product.id,
            product_name=label[:150],
            batch_number=product.batch_number,
            movement_type=movement_type,
            quantity_delta=delta,
            balance_after=product.quantity,
            reference=reference[:150],
            user_id=user_id,
            username_snapshot=username,
        )
    )


def generate_sequence_number(prefix, model_cls, column_name):
    today_stamp = ist_now().strftime("%Y%m%d")
    pattern = f"{prefix}-{today_stamp}-%"
    col = getattr(model_cls, column_name)
    latest = db.session.query(col).filter(col.like(pattern)).order_by(col.desc()).first()
    next_seq = 1
    if latest and latest[0]:
        try:
            next_seq = int(latest[0].rsplit("-", 1)[-1]) + 1
        except ValueError:
            next_seq = 1
    return f"{prefix}-{today_stamp}-{next_seq:04d}"


def is_safe_redirect(target):
    if not target:
        return False
    ref_url = urlparse(request.host_url)
    test_url = urlparse(target)
    return (not test_url.scheme and not test_url.netloc) or (
        test_url.scheme in ("http", "https") and ref_url.netloc == test_url.netloc
    )
