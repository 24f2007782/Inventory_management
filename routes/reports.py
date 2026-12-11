import csv
import io
from datetime import datetime, timedelta

from flask import Blueprint, Response, render_template, request
from flask_login import login_required
from sqlalchemy import func

from extensions import db
from models import Product, Sale, SaleItem, StockMovement, ist_today
from routes.helpers import parse_date

reports = Blueprint("reports", __name__, url_prefix="/reports")


def _csv_response(filename, headers, rows):
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    writer.writerows(rows)
    return Response(
        buffer.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@reports.route("/")
@login_required
def index():
    today = ist_today()
    default_start = today - timedelta(days=30)
    start_d = parse_date(request.args.get("start_date")) or default_start
    end_d = parse_date(request.args.get("end_date")) or today
    movement_type = request.args.get("movement_type", "").strip()

    start_dt = datetime.combine(start_d, datetime.min.time())
    end_dt = datetime.combine(end_d + timedelta(days=1), datetime.min.time())

    # Expiry breakdown
    expired_items = (
        Product.query.filter(Product.expiry_date < today, Product.quantity > 0)
        .order_by(Product.expiry_date.asc())
        .all()
    )
    expiring_90 = (
        Product.query.filter(
            Product.expiry_date >= today,
            Product.expiry_date <= today + timedelta(days=90),
            Product.quantity > 0,
        )
        .order_by(Product.expiry_date.asc())
        .all()
    )

    # Low stock reorder report
    low_stock_items = (
        Product.query.filter(Product.quantity <= Product.reorder_level)
        .order_by(Product.quantity.asc(), Product.name.asc())
        .all()
    )

    # Sales & Gross Profit summary for selected window
    sales_in_range = Sale.query.filter(Sale.created_at >= start_dt, Sale.created_at < end_dt).all()
    total_revenue = round(sum(s.total_amount for s in sales_in_range), 2)
    sale_ids = [s.id for s in sales_in_range]

    total_cogs = 0.0
    top_products = []
    if sale_ids:
        total_cogs = round(
            db.session.query(func.coalesce(func.sum(SaleItem.quantity * SaleItem.unit_cost), 0.0))
            .filter(SaleItem.sale_id.in_(sale_ids))
            .scalar()
            or 0.0,
            2,
        )
        top_products = (
            db.session.query(
                SaleItem.product_name,
                func.sum(SaleItem.quantity).label("units_sold"),
                func.sum(SaleItem.line_total).label("revenue"),
            )
            .filter(SaleItem.sale_id.in_(sale_ids))
            .group_by(SaleItem.product_name)
            .order_by(func.sum(SaleItem.line_total).desc())
            .limit(8)
            .all()
        )

    gross_profit = round(total_revenue - total_cogs, 2)
    margin_pct = round((gross_profit / total_revenue) * 100.0, 1) if total_revenue > 0 else 0.0

    movement_query = StockMovement.query
    if movement_type:
        movement_query = movement_query.filter(StockMovement.movement_type == movement_type)
    movements = movement_query.order_by(StockMovement.created_at.desc()).limit(40).all()

    return render_template(
        "reports/index.html",
        start_date=start_d.strftime("%Y-%m-%d"),
        end_date=end_d.strftime("%Y-%m-%d"),
        movement_type=movement_type,
        expired_items=expired_items,
        expiring_90=expiring_90,
        low_stock_items=low_stock_items,
        sales_count=len(sales_in_range),
        total_revenue=total_revenue,
        total_cogs=total_cogs,
        gross_profit=gross_profit,
        margin_pct=margin_pct,
        top_products=top_products,
        movements=movements,
    )


@reports.route("/export/<report_type>")
@login_required
def export_csv(report_type):
    today = ist_today()
    if report_type == "expiry":
        items = (
            Product.query.filter(Product.expiry_date <= today + timedelta(days=90), Product.quantity > 0)
            .order_by(Product.expiry_date.asc())
            .all()
        )
        rows = [
            [
                item.sku or "",
                item.name,
                item.potency,
                item.pack_size,
                item.generic_name,
                item.batch_number,
                item.expiry_date.isoformat(),
                item.days_to_expiry,
                item.quantity,
                f"{item.purchase_price:.2f}",
                f"{item.quantity * item.purchase_price:.2f}",
            ]
            for item in items
        ]
        return _csv_response(
            "homeopathy_expiry_report.csv",
            ["Item Code", "Remedy", "Potency", "Pack Size", "Composition", "Batch", "Expiry Date", "Days Left", "Qty", "Unit Cost (INR)", "At-Risk Cost Value (INR)"],
            rows,
        )

    if report_type == "low_stock":
        items = Product.query.filter(Product.quantity <= Product.reorder_level).order_by(Product.quantity.asc()).all()
        rows = [
            [
                item.sku or "",
                item.name,
                item.potency,
                item.pack_size,
                item.category,
                item.quantity,
                item.reorder_level,
                max(item.reorder_level * 2 - item.quantity, 10),
                item.supplier.name if item.supplier else "",
            ]
            for item in items
        ]
        return _csv_response(
            "homeopathy_low_stock_report.csv",
            ["Item Code", "Remedy", "Potency", "Pack Size", "Category", "Current Qty", "Reorder Level", "Suggested Order Qty", "Supplier"],
            rows,
        )

    if report_type == "movements":
        movements = StockMovement.query.order_by(StockMovement.created_at.desc()).limit(500).all()
        rows = [
            [
                m.created_at.strftime("%Y-%m-%d %H:%M"),
                m.product_name,
                m.batch_number,
                m.movement_type,
                m.quantity_delta,
                m.balance_after,
                m.reference,
                m.username_snapshot,
            ]
            for m in movements
        ]
        return _csv_response(
            "pharmacy_stock_movements.csv",
            ["Timestamp", "Medicine", "Batch", "Type", "Delta", "Balance After", "Reference", "User"],
            rows,
        )

    # Default: full inventory export
    items = Product.query.order_by(Product.name.asc()).all()
    rows = [
        [
            item.sku or "",
            item.hsn_code,
            item.name,
            item.generic_name,
            item.dosage_form,
            item.potency,
            item.pack_size,
            item.manufacturer,
            item.category,
            item.rack_location,
            item.batch_number,
            item.expiry_date.isoformat(),
            item.quantity,
            item.reorder_level,
            f"{item.purchase_price:.2f}",
            f"{item.sale_price:.2f}",
        ]
        for item in items
    ]
    return _csv_response(
        "homeopathy_inventory.csv",
        ["Item Code", "HSN", "Remedy", "Composition", "Form", "Potency", "Pack Size", "Brand", "Category", "Rack", "Batch", "Expiry", "Qty", "Reorder", "Cost (INR)", "MRP (INR)"],
        rows,
    )
