from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required
from sqlalchemy import func, or_

from extensions import db
from models import Customer, Sale
from routes.helpers import roles_required

customers = Blueprint("customers", __name__, url_prefix="/customers")

CUSTOMER_TYPES = ["Clinic / Pharmacy", "Hospital", "Retail Patient"]


def _extract_customer_payload(form):
    name = form.get("name", "").strip()
    customer_type = form.get("customer_type", "Clinic / Pharmacy").strip() or "Clinic / Pharmacy"
    clinic_name = form.get("clinic_name", "").strip()
    license_no = form.get("license_no", "").strip()
    address = form.get("address", "").strip()
    phone = form.get("phone", "").strip()
    email = form.get("email", "").strip()

    if not all([name, address, phone]):
        return None, "Customer name, address, and phone number are required."

    return {
        "name": name,
        "customer_type": customer_type,
        "clinic_name": clinic_name,
        "license_no": license_no,
        "address": address,
        "phone": phone,
        "email": email,
    }, None


@customers.route("/")
@login_required
def list_customers():
    search = request.args.get("q", "").strip()
    ctype = request.args.get("type", "").strip()

    query = Customer.query
    if search:
        like_term = f"%{search}%"
        query = query.filter(
            or_(
                Customer.name.ilike(like_term),
                Customer.clinic_name.ilike(like_term),
                Customer.phone.ilike(like_term),
                Customer.license_no.ilike(like_term),
            )
        )
    if ctype:
        query = query.filter(Customer.customer_type == ctype)

    customer_rows = query.order_by(Customer.name).all()
    spend_rows = (
        db.session.query(Sale.customer_id, func.count(Sale.id), func.coalesce(func.sum(Sale.total_amount), 0.0))
        .filter(Sale.customer_id.isnot(None))
        .group_by(Sale.customer_id)
        .all()
    )
    spend_map = {cid: {"count": cnt, "total": tot} for cid, cnt, tot in spend_rows}

    return render_template(
        "customers/list.html",
        customers=customer_rows,
        spend_map=spend_map,
        customer_types=CUSTOMER_TYPES,
        search=search,
        selected_type=ctype,
    )


@customers.route("/add", methods=["GET", "POST"])
@login_required
def add():
    if request.method == "POST":
        payload, error = _extract_customer_payload(request.form)
        if error:
            flash(error, "error")
        else:
            db.session.add(Customer(**payload))
            db.session.commit()
            flash("Customer added successfully.", "success")
            return redirect(url_for("customers.list_customers"))
    return render_template("customers/form.html", customer=None, customer_types=CUSTOMER_TYPES)


@customers.route("/<int:customer_id>")
@login_required
def detail(customer_id):
    customer = db.session.get(Customer, customer_id)
    if customer is None:
        flash("Customer not found.", "error")
        return redirect(url_for("customers.list_customers"))
    orders = Sale.query.filter_by(customer_id=customer.id).order_by(Sale.created_at.desc()).all()
    total_spent = sum(order.total_amount for order in orders)
    return render_template("customers/detail.html", customer=customer, orders=orders, total_spent=total_spent)


@customers.route("/<int:customer_id>/edit", methods=["GET", "POST"])
@login_required
def edit(customer_id):
    customer = db.session.get(Customer, customer_id)
    if customer is None:
        flash("Customer not found.", "error")
        return redirect(url_for("customers.list_customers"))
    if request.method == "POST":
        payload, error = _extract_customer_payload(request.form)
        if error:
            flash(error, "error")
        else:
            for field, value in payload.items():
                setattr(customer, field, value)
            db.session.commit()
            flash("Customer updated successfully.", "success")
            return redirect(url_for("customers.list_customers"))
    return render_template("customers/form.html", customer=customer, customer_types=CUSTOMER_TYPES)


@customers.route("/<int:customer_id>/delete", methods=["POST"])
@roles_required("Super Admin", "Pharmacist")
def delete(customer_id):
    customer = db.session.get(Customer, customer_id)
    if customer is not None:
        db.session.delete(customer)
        db.session.commit()
        flash("Customer deleted.", "success")
    return redirect(url_for("customers.list_customers"))
