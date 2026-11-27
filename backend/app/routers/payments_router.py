import os
import hmac
import hashlib
import uuid
import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import User, WalletTransaction
from ..schemas import (
    GatewayOrderRequest,
    GatewayVerifyRequest,
    UpiSendRequest,
    GoalUpdateRequest,
)
from ..auth import get_current_user
from .auth_router import serialize_user

router = APIRouter(prefix="/api/payments", tags=["UPI Wallet & QR Payment"])

def record_tx(db: Session, user_id: int, tx_type: str, title: str, amount: float, upi_handle: str = None, order_id: str = None):
    tx = WalletTransaction(
        user_id=user_id,
        tx_ref=f"PSUPI{uuid.uuid4().hex[:8].upper()}",
        gateway_order_id=order_id,
        tx_type=tx_type,
        title=title,
        upi_handle=upi_handle,
        amount=amount,
        status="SUCCESS",
    )
    db.add(tx)
    return tx

@router.post("/gateway/create-order")
async def create_gateway_order(
    payload: GatewayOrderRequest,
    current_user: User = Depends(get_current_user),
):
    if payload.amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be greater than ₹0.")

    rzp_id = os.getenv("RAZORPAY_KEY_ID", "").strip()
    rzp_secret = os.getenv("RAZORPAY_KEY_SECRET", "").strip()

    if rzp_id and rzp_secret:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                "https://api.razorpay.com/v1/orders",
                auth=(rzp_id, rzp_secret),
                json={
                    "amount": int(round(payload.amount * 100)),
                    "currency": "INR",
                    "receipt": f"ps_{current_user.id}_{uuid.uuid4().hex[:6]}",
                },
            )
            if resp.status_code >= 400:
                raise HTTPException(status_code=502, detail="Payment gateway order creation failed.")
            order_data = resp.json()
            return {
                "mode": "live_razorpay",
                "key_id": rzp_id,
                "order_id": order_data["id"],
                "amount": payload.amount,
                "currency": "INR",
            }

    return {
        "mode": "upi_wallet_order",
        "order_id": f"order_ps_{uuid.uuid4().hex[:10]}",
        "amount": payload.amount,
        "currency": "INR",
    }

@router.post("/gateway/verify")
def verify_gateway_payment(
    payload: GatewayVerifyRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    rzp_secret = os.getenv("RAZORPAY_KEY_SECRET", "").strip()
    if rzp_secret and payload.payment_id and payload.signature:
        expected = hmac.new(
            rzp_secret.encode(),
            f"{payload.order_id}|{payload.payment_id}".encode(),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(expected, payload.signature):
            raise HTTPException(status_code=400, detail="Invalid payment gateway signature.")

    if payload.purpose == "activation_100":
        current_user.registration_fee_paid = True
        record_tx(db, current_user.id, "debit", "₹100 Student Activation Pass", 100.0, current_user.upi_id, payload.order_id)
        msg = "₹100 Student Registration activated!"
    else:
        current_user.wallet_balance = (current_user.wallet_balance or 0.0) + float(payload.amount)
        handle = (payload.sender_upi_id or "").strip() or f"{payload.upi_app or 'UPI'}@upi"
        record_tx(db, current_user.id, "credit", f"Received via {payload.upi_app or 'UPI'}", float(payload.amount), handle, payload.order_id)
        msg = f"₹{payload.amount:.0f} received into Pocket UPI Wallet!"

    db.commit()
    db.refresh(current_user)
    return {"status": "success", "message": msg, "user": serialize_user(current_user)}

@router.get("/wallet")
def get_wallet_details(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != "student":
        raise HTTPException(status_code=403, detail="Pocket UPI Wallet is isolated to student accounts.")
    txs = (
        db.query(WalletTransaction)
        .filter(WalletTransaction.user_id == current_user.id)
        .order_by(WalletTransaction.id.desc())
        .limit(25)
        .all()
    )
    return {
        "user": serialize_user(current_user),
        "transactions": [
            {
                "id": t.id,
                "tx_ref": t.tx_ref,
                "tx_type": t.tx_type,
                "title": t.title,
                "upi_handle": t.upi_handle,
                "amount": round(t.amount, 2),
                "status": t.status,
                "created_at": t.created_at.strftime("%Y-%m-%d %H:%M"),
            }
            for t in txs
        ],
    }

@router.post("/wallet/send-upi")
def send_money_via_upi(
    payload: UpiSendRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != "student":
        raise HTTPException(status_code=403, detail="Student wallet access required.")
    dest = (payload.recipient_upi_id or "").strip()
    if "@" not in dest or len(dest) < 5:
        raise HTTPException(status_code=400, detail="Enter or scan a valid UPI ID (e.g., merchant@okicici).")
    if payload.amount <= 0:
        raise HTTPException(status_code=400, detail="Enter a valid amount to pay.")
    if (current_user.wallet_balance or 0.0) < payload.amount:
        raise HTTPException(status_code=400, detail="Insufficient Pocket UPI Wallet balance. Receive or add UPI funds first.")

    current_user.wallet_balance = (current_user.wallet_balance or 0.0) - float(payload.amount)
    note_label = (payload.note or "").strip() or "UPI / QR Payment"
    record_tx(db, current_user.id, "debit", note_label, float(payload.amount), dest)
    db.commit()
    db.refresh(current_user)
    return {"message": f"Paid ₹{payload.amount:.0f} to {dest} from Pocket UPI Wallet!", "user": serialize_user(current_user)}

@router.post("/wallet/set-goal")
def set_pocket_goal(
    payload: GoalUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != "student":
        raise HTTPException(status_code=403, detail="Student wallet access required.")
    if payload.pocket_goal < 100:
        raise HTTPException(status_code=400, detail="Pocket goal must be at least ₹100.")
    current_user.pocket_goal = float(payload.pocket_goal)
    db.commit()
    db.refresh(current_user)
    return {"message": f"Pocket money goal updated to ₹{payload.pocket_goal:.0f}!", "user": serialize_user(current_user)}
