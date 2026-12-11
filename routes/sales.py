from datetime import datetime, timedelta

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_

from extensions import db
from models import Customer, Product, Sale, SaleItem, ist_today
from routes.helpers import generate_sequence_number, log_stock_movement, parse_date, parse_float, parse_int

sales = Blueprint("sales", __name__, url_prefix="/sales")

PAYMENT_METHODS = ["Cash", "UPI", "Card", "Net Banking / NEFT", "Credit"]


@sales.route("/")
@login_required
def list_sales():
    search = request.args.get("q", "").strip()
    start_str = request.args.get("start_date", "").strip()
    end_str = request.args.get("end_date", "").strip()
    page = max(parse_int(request.args.get("page"), default=1), 1)

    query = Sale.query
    if search:
        like_term = f"%{search}%"
        query = query.filter(
            or_(
                Sale.invoice_number.ilike(like_term),
                Sale.customer_name_snapshot.ilike(like_term),
                Sale.prescription_ref.ilike(like_term),
            )
        )

    start_d = parse_date(start_str)
    end_d = parse_date(end_str)
    if start_d:
        query = query.filter(Sale.created_at >= datetime.combine(start_d, datetime.min.time()))
    if end_d:
        query = query.filter(Sale.created_at < datetime.combine(end_d + timedelta(days=1), datetime.min.time()))

    pagination = query.order_by(Sale.created_at.desc()).paginate(page=page, per_page=20, error_out=False)
    return render_template(
        "sales/list.html",
        sales=pagination.items,
        pagination=pagination,
        search=search,
        start_date=start_str,
        end_date=end_str,
    )


@sales.route("/new", methods=["GET", "POST"])
@login_required
def new_sale():
    today = ist_today()
    available_products = (
        Product.query.filter(Product.quantity > 0, Product.expiry_date >= today)
        .order_by(Product.name.asc(), Product.potency.asc(), Product.expiry_date.asc())
        .all()
    )
    customers = Customer.query.order_by(Customer.name).all()

    if request.method == "POST":
        customer_id = parse_int(request.form.get("customer_id")) if request.form.get("customer_id") else None
        customer = db.session.get(Customer, customer_id) if customer_id else None
        walkin_name = request.form.get("walkin_name", "").strip()
        customer_name = (
            f"{customer.name} ({customer.clinic_name})" if customer and customer.clinic_name else (customer.name if customer else (walkin_name or "Walk-in Patient"))
        )

        prescription_ref = request.form.get("prescription_ref", "").strip()
        doctor_name = request.form.get("doctor_name", "").strip()
        payment_method = request.form.get("payment_method", "Cash").strip() or "Cash"
        payment_status = "Pending" if payment_method == "Credit" else "Paid"
        discount_percent = parse_float(request.form.get("discount_percent", 0), default=0.0, min_value=0.0)
        tax_percent = parse_float(request.form.get("tax_percent", 0), default=0.0, min_value=0.0)
        notes = request.form.get("notes", "").strip()

        if discount_percent is None or discount_percent > 100 or tax_percent is None or tax_percent > 50:
            flash("Invalid discount or tax percentage.", "error")
            return redirect(url_for("sales.new_sale"))

        product_ids = request.form.getlist("product_id[]")
        quantities = request.form.getlist("quantity[]")

        # Aggregate requested quantities per product to validate stock atomically
        requested_by_product = {}
        for raw_pid, raw_qty in zip(product_ids, quantities):
            pid = parse_int(raw_pid)
            qty = parse_int(raw_qty, min_value=1)
            if not pid:
                continue
            if qty is None:
                flash("All selected items must have a quantity of at least 1.", "error")
                return redirect(url_for("sales.new_sale"))
            requested_by_product[pid] = requested_by_product.get(pid, 0) + qty

        if not requested_by_product:
            flash("Please add at least one medicine to dispense.", "error")
            return redirect(url_for("sales.new_sale"))

        line_items_data = []
        requires_rx = False
        subtotal = 0.0

        for pid, qty in requested_by_product.items():
            product = db.session.get(Product, pid)
            if product is None:
                flash("One of the selected medicines no longer exists.", "error")
                return redirect(url_for("sales.new_sale"))
            if product.expiry_date < today:
                flash(f"Blocked: {product.name} (Batch {product.batch_number}) is expired and cannot be dispensed.", "error")
                return redirect(url_for("sales.new_sale"))
            if qty > product.quantity:
                flash(f"Insufficient stock for {product.name} (Requested {qty}, Available {product.quantity}).", "error")
                return redirect(url_for("sales.new_sale"))

            if product.requires_prescription:
                requires_rx = True

            unit_price = product.effective_sale_price
            line_total = round(unit_price * qty, 2)
            subtotal += line_total
            line_items_data.append((product, qty, unit_price, line_total))

        if requires_rx and not prescription_ref:
            flash("Prescription Reference / Rx Number is required when dispensing Rx-only medicines.", "error")
            return redirect(url_for("sales.new_sale"))

        subtotal = round(subtotal, 2)
        discount_amount = round(subtotal * (discount_percent / 100.0), 2)
        taxable_amount = max(subtotal - discount_amount, 0.0)
        tax_amount = round(taxable_amount * (tax_percent / 100.0), 2)
        total_amount = round(taxable_amount + tax_amount, 2)

        invoice_number = generate_sequence_number("INV", Sale, "invoice_number")
        sale = Sale(
            invoice_number=invoice_number,
            customer_id=customer.id if customer else None,
            customer_name_snapshot=customer_name,
            user_id=current_user.id,
            dispensed_by=current_user.username,
            prescription_ref=prescription_ref,
            doctor_name=doctor_name,
            payment_method=payment_method,
            payment_status=payment_status,
            subtotal=subtotal,
            discount_amount=discount_amount,
            tax_percent=tax_percent,
            tax_amount=tax_amount,
            total_amount=total_amount,
            notes=notes,
        )
        db.session.add(sale)
        db.session.flush()

        for product, qty, unit_price, line_total in line_items_data:
            product.quantity -= qty
            db.session.add(
                SaleItem(
                    sale_id=sale.id,
                    product_id=product.id,
                    product_name=product.name,
                    generic_name=product.generic_name,
                    potency=product.potency,
                    pack_size=product.pack_size,
                    batch_number=product.batch_number,
                    quantity=qty,
                    unit_price=unit_price,
                    unit_cost=product.purchase_price,
                    line_total=line_total,
                )
            )
            log_stock_movement(product, "SALE", -qty, f"Dispensed {invoice_number}")

        db.session.commit()
        flash(f"Invoice {invoice_number} created and stock updated.", "success")
        return redirect(url_for("sales.view_sale", sale_id=sale.id))

    return render_template(
        "sales/new.html",
        products=available_products,
        customers=customers,
        payment_methods=PAYMENT_METHODS,
    )


@sales.route("/<int:sale_id>")
@login_required
def view_sale(sale_id):
    sale = db.session.get(Sale, sale_id)
    if sale is None:
        flash("Invoice not found.", "error")
        return redirect(url_for("sales.list_sales"))
    return render_template("sales/detail.html", sale=sale)


@sales.route("/<int:sale_id>/mark-paid", methods=["POST"])
@login_required
def mark_paid(sale_id):
    sale = db.session.get(Sale, sale_id)
    if sale is None:
        flash("Invoice not found.", "error")
        return redirect(url_for("sales.list_sales"))
    sale.payment_status = "Paid"
    db.session.commit()
    flash(f"Invoice {sale.invoice_number} marked as Paid.", "success")
    return redirect(url_for("sales.view_sale", sale_id=sale.id))
