from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required
from sqlalchemy import func, or_

from extensions import db
from models import Product, Purchase, Supplier
from routes.helpers import roles_required

suppliers = Blueprint("suppliers", __name__, url_prefix="/suppliers")

PAYMENT_TERMS = ["Cash on Delivery", "Net 7", "Net 15", "Net 30", "Net 60"]


def _extract_supplier_payload(form):
    name = form.get("name", "").strip()
    contact_person = form.get("contact_person", "").strip()
    phone = form.get("phone", "").strip()
    email = form.get("email", "").strip()
    address = form.get("address", "").strip()
    license_no = form.get("license_no", "").strip()
    payment_terms = form.get("payment_terms", "Net 30").strip() or "Net 30"

    if not name or not phone:
        return None, "Supplier name and phone number are required."

    return {
        "name": name,
        "contact_person": contact_person,
        "phone": phone,
        "email": email,
        "address": address,
        "license_no": license_no,
        "payment_terms": payment_terms,
    }, None


@suppliers.route("/")
@login_required
def list_suppliers():
    search = request.args.get("q", "").strip()
    query = Supplier.query
    if search:
        like_term = f"%{search}%"
        query = query.filter(
            or_(
                Supplier.name.ilike(like_term),
                Supplier.contact_person.ilike(like_term),
                Supplier.phone.ilike(like_term),
                Supplier.license_no.ilike(like_term),
            )
        )

    supplier_rows = query.order_by(Supplier.name).all()
    product_counts = dict(
        db.session.query(Product.supplier_id, func.count(Product.id))
        .filter(Product.supplier_id.isnot(None))
        .group_by(Product.supplier_id)
        .all()
    )
    purchase_totals = dict(
        db.session.query(Purchase.supplier_id, func.coalesce(func.sum(Purchase.total_cost), 0.0))
        .filter(Purchase.supplier_id.isnot(None))
        .group_by(Purchase.supplier_id)
        .all()
    )

    return render_template(
        "suppliers/list.html",
        suppliers=supplier_rows,
        product_counts=product_counts,
        purchase_totals=purchase_totals,
        search=search,
    )


@suppliers.route("/add", methods=["GET", "POST"])
@roles_required("Super Admin", "Pharmacist")
def add():
    if request.method == "POST":
        payload, error = _extract_supplier_payload(request.form)
        if error:
            flash(error, "error")
        else:
            db.session.add(Supplier(**payload))
            db.session.commit()
            flash("Supplier added successfully.", "success")
            return redirect(url_for("suppliers.list_suppliers"))
    return render_template("suppliers/form.html", supplier=None, payment_terms=PAYMENT_TERMS)


@suppliers.route("/<int:supplier_id>/edit", methods=["GET", "POST"])
@roles_required("Super Admin", "Pharmacist")
def edit(supplier_id):
    supplier = db.session.get(Supplier, supplier_id)
    if supplier is None:
        flash("Supplier not found.", "error")
        return redirect(url_for("suppliers.list_suppliers"))
    if request.method == "POST":
        payload, error = _extract_supplier_payload(request.form)
        if error:
            flash(error, "error")
        else:
            for field, value in payload.items():
                setattr(supplier, field, value)
            db.session.commit()
            flash("Supplier updated successfully.", "success")
            return redirect(url_for("suppliers.list_suppliers"))
    return render_template("suppliers/form.html", supplier=supplier, payment_terms=PAYMENT_TERMS)


@suppliers.route("/<int:supplier_id>/delete", methods=["POST"])
@roles_required("Super Admin", "Pharmacist")
def delete(supplier_id):
    supplier = db.session.get(Supplier, supplier_id)
    if supplier is not None:
        db.session.delete(supplier)
        db.session.commit()
        flash("Supplier deleted.", "success")
    return redirect(url_for("suppliers.list_suppliers"))
