from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from .database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    phone = Column(String(25), unique=True, index=True, nullable=False)
    email = Column(String(150), unique=True, index=True, nullable=True)
    google_sub = Column(String(120), nullable=True)
    role = Column(String(20), nullable=False)
    location = Column(String(150), default="Kunnamkulam, Kerala")
    preferred_lang = Column(String(10), default="en")

    institution_type = Column(String(120), nullable=True)
    skills = Column(String(255), nullable=True)
    registration_completed = Column(Boolean, default=False)
    registration_fee_paid = Column(Boolean, default=False)

    upi_id = Column(String(120), nullable=True)
    wallet_balance = Column(Float, default=0.0)
    pocket_goal = Column(Float, default=3000.0)

    business_name = Column(String(150), nullable=True)

    aadhaar_number = Column(String(20), nullable=True)
    pan_number = Column(String(20), nullable=True)
    driving_license = Column(String(30), nullable=True)
    kyc_verified = Column(Boolean, default=False)
    kyc_verification_mode = Column(String(40), default="pending")

    rating = Column(Float, default=5.0)
    rating_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

class WalletTransaction(Base):
    __tablename__ = "wallet_transactions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    tx_ref = Column(String(60), nullable=False)
    gateway_order_id = Column(String(80), nullable=True)
    tx_type = Column(String(30), nullable=False)
    title = Column(String(160), nullable=False)
    upi_handle = Column(String(120), nullable=True)
    amount = Column(Float, nullable=False)
    status = Column(String(30), default="SUCCESS")
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User")

class Shift(Base):
    __tablename__ = "shifts"

    id = Column(Integer, primary_key=True, index=True)
    shopkeeper_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    job_mode = Column(String(20), default="offline")
    title = Column(String(150), nullable=False)
    category = Column(String(100), nullable=False)
    description = Column(Text, nullable=False)
    location = Column(String(150), nullable=False)
    shift_date = Column(String(30), nullable=True)
    shift_time = Column(String(80), nullable=False)
    pay_amount = Column(Float, nullable=False)
    is_urgent_sos = Column(Boolean, default=False)
    status = Column(String(30), default="open")
    assigned_student_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    start_otp = Column(String(6), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    shopkeeper = relationship("User", foreign_keys=[shopkeeper_id])
    assigned_student = relationship("User", foreign_keys=[assigned_student_id])

class ShiftApplication(Base):
    __tablename__ = "shift_applications"

    id = Column(Integer, primary_key=True, index=True)
    shift_id = Column(Integer, ForeignKey("shifts.id"), nullable=False)
    student_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    note = Column(String(255), default="Ready to work on time!")
    screening_note = Column(String(255), nullable=True)
    status = Column(String(30), default="pending")
    created_at = Column(DateTime, default=datetime.utcnow)

    shift = relationship("Shift")
    student = relationship("User")

class MaskedCallLog(Base):
    __tablename__ = "masked_call_logs"

    id = Column(Integer, primary_key=True, index=True)
    application_id = Column(Integer, ForeignKey("shift_applications.id"), nullable=False)
    shopkeeper_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    student_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    bridge_code = Column(String(40), nullable=False)
    virtual_number = Column(String(30), default="+91-80-4719-XXXX")
    status = Column(String(30), default="BRIDGE_CONNECTED")
    created_at = Column(DateTime, default=datetime.utcnow)
