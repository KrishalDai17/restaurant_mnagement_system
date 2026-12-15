# backend/app/api/v1/cashier.py
# Phase 5: Cashier Module – Payments, Bills, Invoice PDF

from fastapi import APIRouter, Depends, HTTPException, status, Response
from fastapi.responses import StreamingResponse
from typing import Optional, List
from datetime import datetime
from uuid import UUID
import uuid
import logging
import io

from app.security.permissions import (
    get_current_active_user, CurrentUser,
    require_permission, require_cashier
)
from app.schemas import (
    ProcessPaymentRequest, PaymentResponse,
    BillResponse, OrderResponse, SuccessResponse
)

logger = logging.getLogger(__name__)

cashier_router = APIRouter(prefix="/cashier", tags=["Cashier"])

# Shared in-memory stores (in production: real DB)
from app.api.v1.orders_tables_kitchen import ORDERS_DB, TABLES_DB

PAYMENTS_DB: dict = {}

TAX_RATE = 0.13  # 13% VAT

# =====================================================
# GET BILL / CALCULATE ORDER TOTAL
# =====================================================

@cashier_router.get(
    "/orders/{order_id}/bill",
    response_model=BillResponse,
    summary="Get Bill for Order"
)
async def get_bill(
    order_id: UUID,
    current_user: CurrentUser = Depends(require_permission("cashier.view_bills")),
):
    """
    Get the full bill breakdown for an order.
    Shows itemised list, subtotal, VAT (13%), and grand total.
    
    Example:
    - Chicken Momo x2 @ Rs 180 = Rs 360
    - Chowmein x1 @ Rs 200 = Rs 200
    - Coke x3 @ Rs 80 = Rs 240
    - Subtotal: Rs 800
    - VAT (13%): Rs 104
    - Grand Total: Rs 904
    """
    order = ORDERS_DB.get(str(order_id))
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    subtotal = float(order["subtotal"])
    tax_amount = round(subtotal * TAX_RATE, 2)
    discount_amount = float(order.get("discount_amount", 0))
    total_amount = round(subtotal + tax_amount - discount_amount, 2)
    
    payment = PAYMENTS_DB.get(str(order_id))
    payment_response = PaymentResponse(**payment) if payment else None
    
    from api_orders_tables_kitchen import _build_order_response
    order_response = _build_order_response(order)
    
    return BillResponse(
        order=order_response,
        subtotal=subtotal,
        tax_rate=TAX_RATE * 100,
        tax_amount=tax_amount,
        discount_amount=discount_amount,
        total_amount=total_amount,
        payment=payment_response,
    )

# =====================================================
# PROCESS PAYMENT
# =====================================================

@cashier_router.post(
    "/payments",
    response_model=PaymentResponse,
    status_code=201,
    summary="Process Payment"
)
async def process_payment(
    body: ProcessPaymentRequest,
    current_user: CurrentUser = Depends(require_permission("cashier.process_payment")),
):
    """
    Process payment for a completed order.
    Supports: Cash, Card, QR Payment, Mobile Banking.
    
    After payment:
    - Order status → paid
    - Table status → cleaning (then available)
    - Inventory deducted via recipe mapping
    - Invoice generated and stored
    """
    order = ORDERS_DB.get(str(body.order_id))
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    if order["status"] == "paid":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Order has already been paid"
        )
    
    if order["status"] == "cancelled":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot process payment for a cancelled order"
        )
    
    total_amount = float(order["total_amount"])
    payment_amount = total_amount  # Always charge the exact total
    
    # For cash payments, validate tendered amount
    change_amount = 0.0
    if body.payment_method.value == "cash" and body.amount_tendered:
        if body.amount_tendered < total_amount:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Tendered amount Rs {body.amount_tendered:.2f} is less than total Rs {total_amount:.2f}"
            )
        change_amount = round(body.amount_tendered - total_amount, 2)
    
    payment_id = uuid.uuid4()
    now = datetime.utcnow()
    
    payment = {
        "id": payment_id,
        "order_id": body.order_id,
        "amount": payment_amount,
        "payment_method": body.payment_method.value,
        "status": "completed",
        "transaction_id": body.transaction_id,
        "reference_number": body.reference_number or f"PAY-{now.strftime('%Y%m%d%H%M%S')}",
        "notes": body.notes,
        "change_amount": change_amount,
        "processed_by": current_user.username,
        "processed_at": now,
    }
    
    PAYMENTS_DB[str(body.order_id)] = payment
    
    # Update order status to paid
    order["status"] = "paid"
    order["completed_at"] = now
    order["updated_at"] = now
    ORDERS_DB[str(body.order_id)] = order
    
    # Free the table
    table = TABLES_DB.get(str(order["table_id"]))
    if table:
        table["status"] = "cleaning"
        table["current_order_id"] = None
        table["updated_at"] = now
        TABLES_DB[str(order["table_id"])] = table
    
    logger.info(
        f"Payment Rs {payment_amount:.2f} processed by {current_user.username} "
        f"for order {order['order_number']} via {body.payment_method.value}"
    )
    
    # In production:
    # - Deduct inventory via recipe mapping
    # - Store audit log
    # - Broadcast WebSocket event (payment completed)
    # - Generate PDF invoice
    
    return PaymentResponse(
        id=payment["id"],
        order_id=payment["order_id"],
        amount=payment["amount"],
        payment_method=payment["payment_method"],
        status=payment["status"],
        transaction_id=payment.get("transaction_id"),
        reference_number=payment.get("reference_number"),
        change_amount=payment.get("change_amount"),
        processed_by=payment.get("processed_by"),
        processed_at=payment["processed_at"],
    )

# =====================================================
# PAYMENT HISTORY
# =====================================================

@cashier_router.get(
    "/payments",
    response_model=List[PaymentResponse],
    summary="List Payments"
)
async def list_payments(
    current_user: CurrentUser = Depends(require_permission("cashier.view_bills")),
):
    """List all processed payments"""
    payments = []
    for p in PAYMENTS_DB.values():
        payments.append(PaymentResponse(
            id=p["id"],
            order_id=p["order_id"],
            amount=p["amount"],
            payment_method=p["payment_method"],
            status=p["status"],
            transaction_id=p.get("transaction_id"),
            reference_number=p.get("reference_number"),
            change_amount=p.get("change_amount"),
            processed_by=p.get("processed_by"),
            processed_at=p["processed_at"],
        ))
    
    payments.sort(key=lambda x: x.processed_at, reverse=True)
    return payments

# =====================================================
# GENERATE INVOICE PDF
# =====================================================

@cashier_router.get(
    "/orders/{order_id}/invoice",
    summary="Generate Invoice PDF"
)
async def generate_invoice(
    order_id: UUID,
    current_user: CurrentUser = Depends(require_permission("cashier.view_bills")),
):
    """
    Generate a printable PDF invoice for a paid order.
    Returns a PDF file as a StreamingResponse.
    """
    order = ORDERS_DB.get(str(order_id))
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    payment = PAYMENTS_DB.get(str(order_id))
    
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.units import cm
        from reportlab.lib import colors
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, HRFlowable
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=2*cm,
            leftMargin=2*cm,
            topMargin=2*cm,
            bottomMargin=2*cm
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "Title", parent=styles["Heading1"],
            alignment=TA_CENTER, fontSize=18, spaceAfter=4
        )
        subtitle_style = ParagraphStyle(
            "Sub", parent=styles["Normal"],
            alignment=TA_CENTER, fontSize=10, textColor=colors.grey
        )
        right_style = ParagraphStyle(
            "Right", parent=styles["Normal"], alignment=TA_RIGHT, fontSize=9
        )
        normal_small = ParagraphStyle(
            "NSmall", parent=styles["Normal"], fontSize=9
        )

        elements = []

        # Header
        elements.append(Paragraph("🍽️ Restaurant Management System", title_style))
        elements.append(Paragraph("Tax Invoice / Receipt", subtitle_style))
        elements.append(Spacer(1, 0.3*cm))
        elements.append(HRFlowable(width="100%", thickness=1, color=colors.black))
        elements.append(Spacer(1, 0.3*cm))

        # Invoice metadata
        invoice_no = f"INV-{order['order_number']}"
        paid_at = payment["processed_at"].strftime("%Y-%m-%d %H:%M") if payment else "—"
        meta_data = [
            ["Invoice No:", invoice_no, "Order No:", order["order_number"]],
            ["Date:", paid_at, "Table:", str(TABLES_DB.get(str(order["table_id"]), {}).get("table_number", "—"))],
            ["Waiter:", str(order.get("waiter_id", "—"))[:8] + "...", "Guests:", str(order.get("guest_count", "—"))],
        ]
        meta_table = Table(meta_data, colWidths=[3*cm, 6*cm, 3*cm, 5*cm])
        meta_table.setStyle(TableStyle([
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        elements.append(meta_table)
        elements.append(Spacer(1, 0.4*cm))
        elements.append(HRFlowable(width="100%", thickness=0.5, color=colors.grey))
        elements.append(Spacer(1, 0.3*cm))

        # Order items table
        item_header = ["#", "Item", "Qty", "Unit Price (Rs)", "Total (Rs)"]
        item_rows = [item_header]

        for idx, item in enumerate(order.get("items", []), 1):
            item_rows.append([
                str(idx),
                f"Item #{str(item.get('menu_item_id', ''))[:8]}",
                str(item["quantity"]),
                f"{float(item['unit_price']):,.2f}",
                f"{float(item['total_price']):,.2f}",
            ])

        item_table = Table(
            item_rows,
            colWidths=[1*cm, 7*cm, 2*cm, 4*cm, 4*cm]
        )
        item_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2C3E50")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
            ("ALIGN", (0, 0), (1, -1), "LEFT"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8F9FA")]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DEE2E6")),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        elements.append(item_table)
        elements.append(Spacer(1, 0.5*cm))

        # Totals
        subtotal = float(order["subtotal"])
        tax_amount = float(order["tax_amount"])
        discount = float(order.get("discount_amount", 0))
        total = float(order["total_amount"])

        totals_data = [
            ["", "", "Subtotal:", f"Rs {subtotal:,.2f}"],
            ["", "", f"VAT ({int(TAX_RATE*100)}%):", f"Rs {tax_amount:,.2f}"],
        ]
        if discount > 0:
            totals_data.append(["", "", "Discount:", f"-Rs {discount:,.2f}"])
        totals_data.append(["", "", "GRAND TOTAL:", f"Rs {total:,.2f}"])

        totals_table = Table(totals_data, colWidths=[1*cm, 6*cm, 5*cm, 5*cm])
        totals_table.setStyle(TableStyle([
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
            ("FONTNAME", (2, -1), (-1, -1), "Helvetica-Bold"),
            ("FONTSIZE", (2, -1), (-1, -1), 12),
            ("BACKGROUND", (2, -1), (-1, -1), colors.HexColor("#2C3E50")),
            ("TEXTCOLOR", (2, -1), (-1, -1), colors.white),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        elements.append(totals_table)

        # Payment info
        if payment:
            elements.append(Spacer(1, 0.4*cm))
            elements.append(HRFlowable(width="100%", thickness=0.5, color=colors.grey))
            elements.append(Spacer(1, 0.2*cm))
            method = payment["payment_method"].replace("_", " ").title()
            ref = payment.get("reference_number", "—")
            change = payment.get("change_amount", 0)
            elements.append(Paragraph(
                f"<b>Payment Method:</b> {method} &nbsp;&nbsp; "
                f"<b>Reference:</b> {ref} &nbsp;&nbsp; "
                f"<b>Change:</b> Rs {change:,.2f}",
                normal_small
            ))

        # Footer
        elements.append(Spacer(1, 0.6*cm))
        elements.append(HRFlowable(width="100%", thickness=1, color=colors.black))
        elements.append(Spacer(1, 0.2*cm))
        elements.append(Paragraph("Thank you for dining with us! 🙏", subtitle_style))
        elements.append(Paragraph(
            "Please keep this receipt for your records.",
            ParagraphStyle("Footer", parent=styles["Normal"], alignment=TA_CENTER, fontSize=8, textColor=colors.grey)
        ))

        doc.build(elements)
        buffer.seek(0)

        return StreamingResponse(
            buffer,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f"attachment; filename=invoice_{order['order_number']}.pdf"
            }
        )

    except ImportError:
        # If reportlab is not installed, return a plain text invoice
        invoice_text = _generate_text_invoice(order, payment)
        return Response(
            content=invoice_text,
            media_type="text/plain",
            headers={"Content-Disposition": f"attachment; filename=invoice_{order['order_number']}.txt"}
        )

def _generate_text_invoice(order: dict, payment: Optional[dict]) -> str:
    """Generate plain text invoice as fallback"""
    lines = [
        "=" * 50,
        "    RESTAURANT MANAGEMENT SYSTEM",
        "         TAX INVOICE / RECEIPT",
        "=" * 50,
        f"Invoice No : INV-{order['order_number']}",
        f"Order No   : {order['order_number']}",
        f"Date       : {datetime.utcnow().strftime('%Y-%m-%d %H:%M')}",
        "-" * 50,
        f"{'ITEM':<25} {'QTY':>4} {'PRICE':>9} {'TOTAL':>9}",
        "-" * 50,
    ]

    for item in order.get("items", []):
        name = f"Item #{str(item.get('menu_item_id',''))[:8]}"
        qty = item["quantity"]
        price = float(item["unit_price"])
        total = float(item["total_price"])
        lines.append(f"{name:<25} {qty:>4} {price:>9.2f} {total:>9.2f}")

    subtotal = float(order["subtotal"])
    tax = float(order["tax_amount"])
    discount = float(order.get("discount_amount", 0))
    grand_total = float(order["total_amount"])

    lines += [
        "-" * 50,
        f"{'Subtotal':<38} {subtotal:>9.2f}",
        f"{'VAT (13%)':<38} {tax:>9.2f}",
    ]
    if discount > 0:
        lines.append(f"{'Discount':<38} -{discount:>8.2f}")
    lines += [
        "=" * 50,
        f"{'GRAND TOTAL':<38} {grand_total:>9.2f}",
        "=" * 50,
    ]

    if payment:
        lines += [
            f"Payment Method: {payment['payment_method'].replace('_',' ').title()}",
            f"Reference No  : {payment.get('reference_number', '—')}",
            f"Change        : Rs {payment.get('change_amount', 0):,.2f}",
            "-" * 50,
        ]

    lines += [
        "",
        "   Thank you for dining with us!",
        "=" * 50,
    ]

    return "\n".join(lines)
