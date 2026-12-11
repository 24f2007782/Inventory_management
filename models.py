from datetime import date, datetime, timedelta, timezone
from flask_login import UserMixin
from extensions import db, login_manager

IST = timezone(timedelta(hours=5, minutes=30))


def ist_now():
    return datetime.now(IST).replace(tzinfo=None)


def ist_today():
    return ist_now().date()


@login_manager.user_loader
def load_user(user_id):
    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None


class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False, default="")
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(50), nullable=False, default="Staff")
    active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=ist_now)

    @property
    def is_active(self):
        return self.active

    @property
    def is_admin(self):
        return self.role == "Super Admin"

    @property
    def can_manage_inventory(self):
        return self.role in ("Super Admin", "Pharmacist")


class Supplier(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False, index=True)
    contact_person = db.Column(db.String(120), nullable=False, default="")
    phone = db.Column(db.String(30), nullable=False)
    email = db.Column(db.String(120), nullable=False, default="")
    address = db.Column(db.String(255), nullable=False, default="")
    license_no = db.Column(db.String(80), nullable=False, default="")
    payment_terms = db.Column(db.String(80), nullable=False, default="Net 30")
    created_at = db.Column(db.DateTime, nullable=False, default=ist_now)

    products = db.relationship("Product", back_populates="supplier", lazy=True)
    purchases = db.relationship("Purchase", back_populates="supplier", lazy=True)


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sku = db.Column(db.String(50), unique=True, nullable=True, index=True)
    hsn_code = db.Column(db.String(20), nullable=False, default="30049014")
    name = db.Column(db.String(150), nullable=False, index=True)
    generic_name = db.Column(db.String(150), nullable=False, index=True)
    dosage_form = db.Column(db.String(50), nullable=False, default="Dilution")
    potency = db.Column(db.String(30), nullable=False, default="30C", index=True)
    pack_size = db.Column(db.String(30), nullable=False, default="30 ml", index=True)
    manufacturer = db.Column(db.String(150), nullable=False)
    category = db.Column(db.String(80), nullable=False, index=True)
    rack_location = db.Column(db.String(50), nullable=False, default="")
    batch_number = db.Column(db.String(80), nullable=False, index=True)
    expiry_date = db.Column(db.Date, nullable=False, index=True)
    quantity = db.Column(db.Integer, nullable=False, default=0)
    reorder_level = db.Column(db.Integer, nullable=False, default=10)
    purchase_price = db.Column(db.Float, nullable=False)
    sale_price = db.Column(db.Float, nullable=False)
    discount_percent = db.Column(db.Float, nullable=False, default=0.0)
    is_on_sale = db.Column(db.Boolean, nullable=False, default=False)
    requires_prescription = db.Column(db.Boolean, nullable=False, default=False)
    supplier_id = db.Column(db.Integer, db.ForeignKey("supplier.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=ist_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=ist_now, onupdate=ist_now)

    supplier = db.relationship("Supplier", back_populates="products")

    @property
    def days_to_expiry(self):
        return (self.expiry_date - ist_today()).days

    @property
    def is_expired(self):
        return self.expiry_date < ist_today()

    @property
    def is_expiring_soon(self):
        return 0 <= self.days_to_expiry <= 60

    @property
    def is_low_stock(self):
        return self.quantity <= self.reorder_level

    @property
    def effective_sale_price(self):
        if self.is_on_sale and self.discount_percent > 0:
            return round(self.sale_price * (1.0 - self.discount_percent / 100.0), 2)
        return round(self.sale_price, 2)

    @property
    def margin_percent(self):
        if self.sale_price <= 0:
            return 0.0
        return round(((self.effective_sale_price - self.purchase_price) / self.effective_sale_price) * 100.0, 1) if self.effective_sale_price > 0 else 0.0


class Customer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, index=True)
    customer_type = db.Column(db.String(50), nullable=False, default="Clinic / Pharmacy")
    clinic_name = db.Column(db.String(150), nullable=False, default="")
    license_no = db.Column(db.String(80), nullable=False, default="")
    address = db.Column(db.String(255), nullable=False)
    phone = db.Column(db.String(30), nullable=False)
    email = db.Column(db.String(120), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=ist_now)

    sales = db.relationship("Sale", back_populates="customer", lazy=True)


class Sale(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    invoice_number = db.Column(db.String(40), unique=True, nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer.id", ondelete="SET NULL"), nullable=True)
    customer_name_snapshot = db.Column(db.String(150), nullable=False, default="Walk-in Patient")
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"), nullable=True)
    dispensed_by = db.Column(db.String(80), nullable=False, default="system")
    prescription_ref = db.Column(db.String(80), nullable=False, default="")
    doctor_name = db.Column(db.String(120), nullable=False, default="")
    payment_method = db.Column(db.String(40), nullable=False, default="Cash")
    payment_status = db.Column(db.String(30), nullable=False, default="Paid")
    subtotal = db.Column(db.Float, nullable=False, default=0.0)
    discount_amount = db.Column(db.Float, nullable=False, default=0.0)
    tax_percent = db.Column(db.Float, nullable=False, default=0.0)
    tax_amount = db.Column(db.Float, nullable=False, default=0.0)
    total_amount = db.Column(db.Float, nullable=False, default=0.0)
    notes = db.Column(db.String(255), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=ist_now, index=True)

    customer = db.relationship("Customer", back_populates="sales")
    items = db.relationship("SaleItem", back_populates="sale", cascade="all, delete-orphan", lazy=True)


class SaleItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sale_id = db.Column(db.Integer, db.ForeignKey("sale.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id", ondelete="SET NULL"), nullable=True)
    product_name = db.Column(db.String(150), nullable=False)
    generic_name = db.Column(db.String(150), nullable=False, default="")
    potency = db.Column(db.String(30), nullable=False, default="")
    pack_size = db.Column(db.String(30), nullable=False, default="")
    batch_number = db.Column(db.String(80), nullable=False, default="")
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Float, nullable=False)
    unit_cost = db.Column(db.Float, nullable=False, default=0.0)
    line_total = db.Column(db.Float, nullable=False)

    sale = db.relationship("Sale", back_populates="items")


class Purchase(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    reference_number = db.Column(db.String(40), unique=True, nullable=False, index=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey("supplier.id", ondelete="SET NULL"), nullable=True)
    supplier_name_snapshot = db.Column(db.String(150), nullable=False, default="")
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"), nullable=True)
    received_by = db.Column(db.String(80), nullable=False, default="system")
    total_cost = db.Column(db.Float, nullable=False, default=0.0)
    notes = db.Column(db.String(255), nullable=False, default="")
    received_at = db.Column(db.DateTime, nullable=False, default=ist_now, index=True)

    supplier = db.relationship("Supplier", back_populates="purchases")
    items = db.relationship("PurchaseItem", back_populates="purchase", cascade="all, delete-orphan", lazy=True)


class PurchaseItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    purchase_id = db.Column(db.Integer, db.ForeignKey("purchase.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id", ondelete="SET NULL"), nullable=True)
    product_name = db.Column(db.String(150), nullable=False)
    batch_number = db.Column(db.String(80), nullable=False)
    expiry_date = db.Column(db.Date, nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_cost = db.Column(db.Float, nullable=False)
    line_total = db.Column(db.Float, nullable=False)

    purchase = db.relationship("Purchase", back_populates="items")


class StockMovement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id", ondelete="SET NULL"), nullable=True, index=True)
    product_name = db.Column(db.String(150), nullable=False)
    batch_number = db.Column(db.String(80), nullable=False, default="")
    movement_type = db.Column(db.String(30), nullable=False, index=True)
    quantity_delta = db.Column(db.Integer, nullable=False)
    balance_after = db.Column(db.Integer, nullable=False)
    reference = db.Column(db.String(150), nullable=False, default="")
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"), nullable=True)
    username_snapshot = db.Column(db.String(80), nullable=False, default="system")
    created_at = db.Column(db.DateTime, nullable=False, default=ist_now, index=True)
