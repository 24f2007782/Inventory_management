from datetime import timedelta
from urllib.parse import quote

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required
from sqlalchemy import or_

from extensions import db
from models import Customer, Product, Supplier, ist_today
from routes.helpers import log_stock_movement, parse_date, parse_float, parse_int, roles_required

products = Blueprint("products", __name__, url_prefix="/products")

DOSAGE_FORMS = [
    "Dilution",
    "Mother Tincture (Q)",
    "Bio-Chemic Tablet",
    "Bio-Combination (BC)",
    "Trituration",
    "Patent Drops",
    "Syrup / Tonic",
    "Ointment / Cream",
    "Eye / Ear Drops",
    "Globules / Vehicle",
    "Other",
]
CATEGORIES = [
    "Dilutions",
    "Mother Tinctures (Q)",
    "Bio-Chemic",
    "Bio-Combinations (BC)",
    "Patent Drops & Syrups",
    "Triturations",
    "External / Ointments",
    "Globules & Vehicles",
    "Other",
]
POTENCIES = [
    "Q (Mother Tincture)",
    "1X",
    "3X",
    "6X",
    "12X",
    "30X",
    "200X",
    "3C",
    "6C",
    "12C",
    "30C",
    "200C",
    "1M",
    "10M",
    "50M",
    "CM",
    "LM 0/1",
    "LM 0/2",
    "LM 0/3",
    "LM 0/6",
    "BC",
    "Combination",
    "Patent",
    "Q Base",
    "Vehicle",
]
PACK_SIZES = [
    "10 ml",
    "15 ml",
    "22 ml",
    "30 ml",
    "100 ml",
    "115 ml",
    "200 ml",
    "450 ml",
    "500 ml",
    "25 g",
    "50 g",
    "100 g",
    "450 g",
    "1 kg",
]


def _extract_product_payload(form, existing_product=None):
    name = form.get("name", "").strip()
    generic_name = form.get("generic_name", "").strip()
    manufacturer = form.get("manufacturer", "").strip()
    category = form.get("category", "").strip()
    batch_number = form.get("batch_number", "").strip()
    expiry_date = parse_date(form.get("expiry_date"))
    quantity = parse_int(form.get("quantity"), min_value=0)
    reorder_level = parse_int(form.get("reorder_level"), min_value=0)
    purchase_price = parse_float(form.get("purchase_price"), min_value=0.0)
    sale_price = parse_float(form.get("sale_price"), min_value=0.0)
    discount_percent = parse_float(form.get("discount_percent", 0), default=0.0, min_value=0.0)
    sku = form.get("sku", "").strip() or None
    hsn_code = form.get("hsn_code", "30049014").strip() or "30049014"
    dosage_form = form.get("dosage_form", "Dilution").strip() or "Dilution"
    potency = form.get("potency", "30C").strip() or "30C"
    pack_size = form.get("pack_size", "30 ml").strip() or "30 ml"
    rack_location = form.get("rack_location", "").strip()
    supplier_id = parse_int(form.get("supplier_id")) if form.get("supplier_id") else None

    if not all([name, generic_name, manufacturer, category, batch_number]):
        return None, "Please fill in all required remedy, composition, brand, category, and batch fields."
    if expiry_date is None:
        return None, "Please enter a valid expiry date (YYYY-MM-DD)."
    if quantity is None or reorder_level is None:
        return None, "Quantity and reorder level must be non-negative whole numbers."
    if purchase_price is None or sale_price is None:
        return None, "Purchase price and MRP must be non-negative numbers."
    if discount_percent is None or discount_percent > 90:
        return None, "Discount percentage must be between 0 and 90."

    if sku:
        dup_query = Product.query.filter(Product.sku == sku)
        if existing_product:
            dup_query = dup_query.filter(Product.id != existing_product.id)
        if dup_query.first():
            return None, f"Item Code '{sku}' already belongs to another remedy."

    return {
        "sku": sku,
        "hsn_code": hsn_code,
        "name": name,
        "generic_name": generic_name,
        "dosage_form": dosage_form,
        "potency": potency,
        "pack_size": pack_size,
        "manufacturer": manufacturer,
        "category": category,
        "rack_location": rack_location,
        "batch_number": batch_number,
        "expiry_date": expiry_date,
        "quantity": quantity,
        "reorder_level": reorder_level,
        "purchase_price": purchase_price,
        "sale_price": sale_price,
        "discount_percent": discount_percent,
        "is_on_sale": form.get("is_on_sale") == "on",
        "requires_prescription": form.get("requires_prescription") == "on",
        "supplier_id": supplier_id,
    }, None


@products.route("/")
@login_required
def list_products():
    search = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    potency = request.args.get("potency", "").strip()
    pack_size = request.args.get("pack_size", "").strip()
    status = request.args.get("status", "all").strip()
    sort = request.args.get("sort", "name").strip()
    page = max(parse_int(request.args.get("page"), default=1), 1)

    query = Product.query
    today = ist_today()

    if search:
        like_term = f"%{search}%"
        query = query.filter(
            or_(
                Product.name.ilike(like_term),
                Product.generic_name.ilike(like_term),
                Product.potency.ilike(like_term),
                Product.pack_size.ilike(like_term),
                Product.batch_number.ilike(like_term),
                Product.sku.ilike(like_term),
                Product.manufacturer.ilike(like_term),
            )
        )

    if category:
        query = query.filter(Product.category == category)
    if potency:
        query = query.filter(Product.potency == potency)
    if pack_size:
        query = query.filter(Product.pack_size == pack_size)

    if status == "low":
        query = query.filter(Product.quantity <= Product.reorder_level, Product.quantity > 0)
    elif status == "out":
        query = query.filter(Product.quantity <= 0)
    elif status == "expiring":
        query = query.filter(Product.expiry_date >= today, Product.expiry_date <= today + timedelta(days=60))
    elif status == "expired":
        query = query.filter(Product.expiry_date < today)
    elif status == "rx":
        query = query.filter(Product.requires_prescription.is_(True))
    elif status == "on_sale":
        query = query.filter(Product.is_on_sale.is_(True))

    sort_map = {
        "fefo": (Product.expiry_date.asc(), Product.name.asc()),
        "name": (Product.name.asc(), Product.potency.asc()),
        "stock_asc": (Product.quantity.asc(), Product.name.asc()),
        "stock_desc": (Product.quantity.desc(), Product.name.asc()),
    }
    query = query.order_by(*sort_map.get(sort, sort_map["name"]))

    pagination = query.paginate(page=page, per_page=25, error_out=False)
    categories = [row[0] for row in db.session.query(Product.category).distinct().order_by(Product.category).all()]
    potencies = [row[0] for row in db.session.query(Product.potency).distinct().order_by(Product.potency).all()]
    pack_sizes = [row[0] for row in db.session.query(Product.pack_size).distinct().order_by(Product.pack_size).all()]
    customers = Customer.query.order_by(Customer.name).all()

    return render_template(
        "products/list.html",
        products=pagination.items,
        pagination=pagination,
        customers=customers,
        categories=categories,
        potencies=potencies,
        pack_sizes=pack_sizes,
        search=search,
        selected_category=category,
        selected_potency=potency,
        selected_pack_size=pack_size,
        selected_status=status,
        selected_sort=sort,
    )


@products.route("/add", methods=["GET", "POST"])
@roles_required("Super Admin", "Pharmacist")
def add():
    suppliers = Supplier.query.order_by(Supplier.name).all()
    if request.method == "POST":
        payload, error = _extract_product_payload(request.form)
        if error:
            flash(error, "error")
        else:
            product = Product(**payload)
            db.session.add(product)
            db.session.flush()
            if product.quantity > 0:
                log_stock_movement(product, "INITIAL", product.quantity, "Added new medicine batch")
            db.session.commit()
            flash("Medicine added to inventory.", "success")
            return redirect(url_for("products.list_products"))
    return render_template(
        "products/form.html",
        product=None,
        suppliers=suppliers,
        dosage_forms=DOSAGE_FORMS,
        categories=CATEGORIES,
        potencies=POTENCIES,
        pack_sizes=PACK_SIZES,
    )


@products.route("/<int:product_id>/edit", methods=["GET", "POST"])
@roles_required("Super Admin", "Pharmacist")
def edit(product_id):
    product = db.session.get(Product, product_id)
    if product is None:
        flash("Product not found.", "error")
        return redirect(url_for("products.list_products"))

    suppliers = Supplier.query.order_by(Supplier.name).all()
    if request.method == "POST":
        old_qty = product.quantity
        payload, error = _extract_product_payload(request.form, existing_product=product)
        if error:
            flash(error, "error")
        else:
            for field, value in payload.items():
                setattr(product, field, value)
            delta = product.quantity - old_qty
            if delta != 0:
                log_stock_movement(product, "ADJUSTMENT", delta, "Manual edit on product record")
            db.session.commit()
            flash("Product updated successfully.", "success")
            return redirect(url_for("products.list_products"))

    return render_template(
        "products/form.html",
        product=product,
        suppliers=suppliers,
        dosage_forms=DOSAGE_FORMS,
        categories=CATEGORIES,
        potencies=POTENCIES,
        pack_sizes=PACK_SIZES,
    )


@products.route("/<int:product_id>/adjust", methods=["POST"])
@roles_required("Super Admin", "Pharmacist")
def adjust_stock(product_id):
    product = db.session.get(Product, product_id)
    if product is None:
        flash("Product not found.", "error")
        return redirect(url_for("products.list_products"))

    action_type = request.form.get("action_type", "restock")
    amount = parse_int(request.form.get("amount"), min_value=1)
    reason = request.form.get("reason", "").strip()

    if action_type == "writeoff_expired":
        if product.quantity <= 0:
            flash("No stock remaining to write off.", "error")
            return redirect(url_for("products.list_products"))
        delta = -product.quantity
        product.quantity = 0
        log_stock_movement(product, "EXPIRED_WRITEOFF", delta, reason or "Expired batch quarantine write-off")
        db.session.commit()
        flash(f"Wrote off expired stock for {product.name} ({product.batch_number}).", "success")
        return redirect(url_for("products.list_products"))

    if amount is None:
        flash("Adjustment quantity must be a positive integer.", "error")
        return redirect(url_for("products.list_products"))

    if action_type == "deduct":
        if amount > product.quantity:
            flash("Cannot deduct more units than available in stock.", "error")
            return redirect(url_for("products.list_products"))
        product.quantity -= amount
        log_stock_movement(product, "ADJUSTMENT", -amount, reason or "Stock deduction")
    else:
        product.quantity += amount
        log_stock_movement(product, "ADJUSTMENT", amount, reason or "Quick stock restock")

    db.session.commit()
    flash(f"Updated stock for {product.name} to {product.quantity} units.", "success")
    return redirect(url_for("products.list_products"))


@products.route("/<int:product_id>/delete", methods=["POST"])
@roles_required("Super Admin", "Pharmacist")
def delete(product_id):
    product = db.session.get(Product, product_id)
    if product is not None:
        db.session.delete(product)
        db.session.commit()
        flash("Product deleted.", "success")
    return redirect(url_for("products.list_products"))


@products.route("/whatsapp/<int:customer_id>/<int:product_id>")
@login_required
def whatsapp(customer_id, product_id):
    customer = db.session.get(Customer, customer_id)
    product = db.session.get(Product, product_id)
    if customer is None or product is None:
        flash("Customer or product not found.", "error")
        return redirect(url_for("products.list_products"))

    if product.is_on_sale:
        message = (
            f"Hello {customer.name}, we are offering {product.name} [{product.potency} - {product.pack_size}] "
            f"on clearance/sale at ₹{product.effective_sale_price:.2f} (Batch {product.batch_number}, "
            f"Exp {product.expiry_date.strftime('%d %b %Y')}). Contact us to place your order."
        )
    else:
        message = (
            f"Hello {customer.name}, homoeopathic stock update: {product.name} [{product.potency} - {product.pack_size}] "
            f"({product.manufacturer}) - Batch {product.batch_number}, Exp {product.expiry_date.strftime('%d %b %Y')}, "
            f"Available: {product.quantity} units at ₹{product.sale_price:.2f}."
        )
    digits = "".join(character for character in customer.phone if character.isdigit())
    if len(digits) == 11 and digits.startswith("0"):
        digits = "91" + digits[1:]
    elif len(digits) == 10:
        digits = "91" + digits
    return redirect(f"https://wa.me/{digits}?text={quote(message)}")
