from datetime import datetime, timedelta

from flask import Blueprint, make_response, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func

from extensions import db
from models import Customer, Product, Sale, StockMovement, Supplier, ist_today
from routes.helpers import is_safe_redirect

dashboard = Blueprint("dashboard", __name__)


@dashboard.route("/theme/<theme>")
def set_theme(theme):
    selected_theme = "dark" if theme == "dark" else "light"
    destination = url_for("dashboard.index") if current_user.is_authenticated else url_for("auth.login")
    if is_safe_redirect(request.referrer):
        destination = request.referrer
    response = make_response(redirect(destination))
    response.set_cookie("theme", selected_theme, max_age=60 * 60 * 24 * 365, httponly=True, samesite="Lax")
    return response


@dashboard.route("/")
@login_required
def index():
    today = ist_today()
    expiry_horizon = today + timedelta(days=60)
    today_start = datetime.combine(today, datetime.min.time())

    total_products = db.session.query(func.count(Product.id)).scalar() or 0
    total_units = db.session.query(func.coalesce(func.sum(Product.quantity), 0)).scalar() or 0
    inventory_cost_value = db.session.query(
        func.coalesce(func.sum(Product.quantity * Product.purchase_price), 0.0)
    ).scalar() or 0.0
    inventory_sale_value = db.session.query(
        func.coalesce(func.sum(Product.quantity * Product.sale_price), 0.0)
    ).scalar() or 0.0
    sale_count = db.session.query(func.count(Product.id)).filter(Product.is_on_sale.is_(True)).scalar() or 0

    low_stock = (
        Product.query.filter(Product.quantity <= Product.reorder_level)
        .order_by(Product.quantity.asc(), Product.name.asc())
        .limit(8)
        .all()
    )
    low_stock_count = db.session.query(func.count(Product.id)).filter(Product.quantity <= Product.reorder_level).scalar() or 0

    expired_items = (
        Product.query.filter(Product.expiry_date < today, Product.quantity > 0)
        .order_by(Product.expiry_date.asc())
        .all()
    )
    expiring_soon = (
        Product.query.filter(
            Product.expiry_date >= today,
            Product.expiry_date <= expiry_horizon,
            Product.quantity > 0,
        )
        .order_by(Product.expiry_date.asc())
        .limit(8)
        .all()
    )
    expiring_count = (
        db.session.query(func.count(Product.id))
        .filter(Product.expiry_date <= expiry_horizon, Product.quantity > 0)
        .scalar()
        or 0
    )

    today_sales_count = (
        db.session.query(func.count(Sale.id)).filter(Sale.created_at >= today_start).scalar() or 0
    )
    today_revenue = (
        db.session.query(func.coalesce(func.sum(Sale.total_amount), 0.0))
        .filter(Sale.created_at >= today_start)
        .scalar()
        or 0.0
    )

    recent_sales = Sale.query.order_by(Sale.created_at.desc()).limit(6).all()
    recent_movements = StockMovement.query.order_by(StockMovement.created_at.desc()).limit(8).all()

    return render_template(
        "index.html",
        total_products=total_products,
        total_units=total_units,
        inventory_cost_value=inventory_cost_value,
        inventory_sale_value=inventory_sale_value,
        low_stock=low_stock,
        low_stock_count=low_stock_count,
        expired_items=expired_items,
        expiring_soon=expiring_soon,
        expiring_count=expiring_count,
        customer_count=db.session.query(func.count(Customer.id)).scalar() or 0,
        supplier_count=db.session.query(func.count(Supplier.id)).scalar() or 0,
        sale_count=sale_count,
        today_sales_count=today_sales_count,
        today_revenue=today_revenue,
        recent_sales=recent_sales,
        recent_movements=recent_movements,
    )
