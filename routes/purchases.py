from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from models import Product, Purchase, PurchaseItem, Supplier
from routes.helpers import generate_sequence_number, log_stock_movement, parse_date, parse_float, parse_int, roles_required

purchases = Blueprint("purchases", __name__, url_prefix="/purchases")


@purchases.route("/")
@login_required
def list_purchases():
    page = max(parse_int(request.args.get("page"), default=1), 1)
    pagination = Purchase.query.order_by(Purchase.received_at.desc()).paginate(page=page, per_page=20, error_out=False)
    return render_template("purchases/list.html", purchases=pagination.items, pagination=pagination)


@purchases.route("/new", methods=["GET", "POST"])
@roles_required("Super Admin", "Pharmacist")
def new_purchase():
    suppliers = Supplier.query.order_by(Supplier.name).all()
    products = Product.query.order_by(Product.name).all()

    if request.method == "POST":
        supplier_id = parse_int(request.form.get("supplier_id"))
        supplier = db.session.get(Supplier, supplier_id) if supplier_id else None
        if supplier is None:
            flash("Please select a valid supplier.", "error")
            return redirect(url_for("purchases.new_purchase"))

        notes = request.form.get("notes", "").strip()
        product_ids = request.form.getlist("product_id[]")
        batches = request.form.getlist("batch_number[]")
        expiries = request.form.getlist("expiry_date[]")
        quantities = request.form.getlist("quantity[]")
        unit_costs = request.form.getlist("unit_cost[]")

        items_payload = []
        total_cost = 0.0

        for raw_pid, raw_batch, raw_exp, raw_qty, raw_cost in zip(product_ids, batches, expiries, quantities, unit_costs):
            pid = parse_int(raw_pid)
            if not pid:
                continue
            product = db.session.get(Product, pid)
            batch_number = raw_batch.strip()
            expiry_date = parse_date(raw_exp)
            qty = parse_int(raw_qty, min_value=1)
            unit_cost = parse_float(raw_cost, min_value=0.0)

            if product is None:
                flash("Invalid medicine selected in purchase lines.", "error")
                return redirect(url_for("purchases.new_purchase"))
            if not batch_number or expiry_date is None:
                flash(f"Batch number and valid expiry date are required for {product.name}.", "error")
                return redirect(url_for("purchases.new_purchase"))
            if qty is None or unit_cost is None:
                flash(f"Quantity (>= 1) and unit cost (>= 0) must be valid for {product.name}.", "error")
                return redirect(url_for("purchases.new_purchase"))

            line_total = round(qty * unit_cost, 2)
            total_cost += line_total
            items_payload.append((product, batch_number, expiry_date, qty, unit_cost, line_total))

        if not items_payload:
            flash("Please add at least one medicine line to receive stock.", "error")
            return redirect(url_for("purchases.new_purchase"))

        ref_number = generate_sequence_number("PO", Purchase, "reference_number")
        purchase = Purchase(
            reference_number=ref_number,
            supplier_id=supplier.id,
            supplier_name_snapshot=supplier.name,
            user_id=current_user.id,
            received_by=current_user.username,
            total_cost=round(total_cost, 2),
            notes=notes,
        )
        db.session.add(purchase)
        db.session.flush()

        for product, batch_number, expiry_date, qty, unit_cost, line_total in items_payload:
            product.quantity += qty
            product.batch_number = batch_number
            product.expiry_date = expiry_date
            product.purchase_price = unit_cost
            product.supplier_id = supplier.id

            db.session.add(
                PurchaseItem(
                    purchase_id=purchase.id,
                    product_id=product.id,
                    product_name=product.name,
                    batch_number=batch_number,
                    expiry_date=expiry_date,
                    quantity=qty,
                    unit_cost=unit_cost,
                    line_total=line_total,
                )
            )
            log_stock_movement(product, "PURCHASE", qty, f"Received {ref_number} ({supplier.name})")

        db.session.commit()
        flash(f"Stock received under {ref_number}.", "success")
        return redirect(url_for("purchases.view_purchase", purchase_id=purchase.id))

    return render_template("purchases/new.html", suppliers=suppliers, products=products)


@purchases.route("/<int:purchase_id>")
@login_required
def view_purchase(purchase_id):
    purchase = db.session.get(Purchase, purchase_id)
    if purchase is None:
        flash("Purchase order not found.", "error")
        return redirect(url_for("purchases.list_purchases"))
    return render_template("purchases/detail.html", purchase=purchase)
