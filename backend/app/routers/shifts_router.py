import random
from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import User, Shift, ShiftApplication
from ..schemas import (
    ShiftCreateRequest,
    ApplyShiftRequest,
    ScreeningNoteRequest,
    VerifyOtpRequest,
)
from ..auth import get_current_user
from .payments_router import record_tx
from .rtc_router import mask_phone

router = APIRouter(prefix="/api/shifts", tags=["Online & Offline Vacancies"])

def expire_past_shifts(db: Session):
    today_str = date.today().isoformat()
    active_offline = db.query(Shift).filter(
        Shift.job_mode == "offline",
        Shift.status.in_(["open", "assigned"])
    ).all()
    changed = False
    for s in active_offline:
        if s.shift_date and s.shift_date < today_str:
            s.status = "expired"
            changed = True
    if changed:
        db.commit()

def serialize_shift(s: Shift, db: Session = None):
    app_count = 0
    if db is not None:
        app_count = db.query(ShiftApplication).filter(ShiftApplication.shift_id == s.id).count()
    return {
        "id": s.id,
        "job_mode": s.job_mode or "offline",
        "shopkeeper_id": s.shopkeeper_id,
        "shopkeeper_name": s.shopkeeper.business_name or s.shopkeeper.name if s.shopkeeper else "Merchant",
        "shopkeeper_phone": s.shopkeeper.phone if s.shopkeeper else "",
        "shopkeeper_rating": round(s.shopkeeper.rating, 1) if s.shopkeeper else 5.0,
        "title": s.title,
        "category": s.category,
        "description": s.description,
        "location": s.location,
        "shift_date": s.shift_date or "Flexible / No Date",
        "shift_time": s.shift_time,
        "pay_amount": s.pay_amount,
        "is_urgent_sos": s.is_urgent_sos,
        "status": s.status,
        "applicant_count": app_count,
        "assigned_student_id": s.assigned_student_id,
        "assigned_student_name": s.assigned_student.name if s.assigned_student else None,
        "start_otp": s.start_otp,
    }

@router.get("/live-feed")
def live_feed(db: Session = Depends(get_db)):
    expire_past_shifts(db)
    open_count = db.query(Shift).filter(Shift.status == "open").count()
    latest = db.query(Shift).filter(Shift.status == "open").order_by(Shift.id.desc()).first()
    return {
        "open_count": open_count,
        "latest_shift_id": latest.id if latest else 0,
        "latest_shift_title": latest.title if latest else None,
    }

@router.post("/create")
def create_shift(
    payload: ShiftCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != "shopkeeper":
        raise HTTPException(status_code=403, detail="Only merchants/employers can post vacancies.")
    if not current_user.kyc_verified:
        raise HTTPException(status_code=403, detail="Mandatory KYC required before posting vacancies.")

    mode = (payload.job_mode or "offline").strip().lower()
    if mode not in ("offline", "online"):
        raise HTTPException(status_code=400, detail="Job mode must be offline or online.")

    today_str = date.today().isoformat()
    if mode == "offline":
        if not payload.shift_date or not payload.shift_date.strip():
            raise HTTPException(status_code=400, detail="Shift date is required for offline vacancies.")
        if payload.shift_date.strip() < today_str:
            raise HTTPException(status_code=400, detail="Offline shift date cannot be in the past.")
        shift_date_val = payload.shift_date.strip()
        loc_val = (payload.location or current_user.location or "Kunnamkulam").strip()
        time_val = (payload.shift_time or "9:00 AM - 5:00 PM").strip()
    else:
        shift_date_val = None
        loc_val = (payload.location or "Remote / Online").strip()
        time_val = (payload.shift_time or "Flexible Multi-Day").strip()

    shift = Shift(
        shopkeeper_id=current_user.id,
        job_mode=mode,
        title=payload.title.strip(),
        category=payload.category.strip(),
        description=payload.description.strip(),
        location=loc_val,
        shift_date=shift_date_val,
        shift_time=time_val,
        pay_amount=payload.pay_amount,
        is_urgent_sos=payload.is_urgent_sos,
        status="open",
    )
    db.add(shift)
    db.commit()
    db.refresh(shift)
    return {
        "message": f"{'Online' if mode == 'online' else 'Offline'} vacancy published! Multiple students can apply until you approve a candidate.",
        "shift": serialize_shift(shift, db),
    }

@router.get("/open")
def list_open_shifts(
    job_mode: Optional[str] = None,
    q_location: Optional[str] = None,
    q_needed: Optional[str] = None,
    db: Session = Depends(get_db)
):
    expire_past_shifts(db)
    query = db.query(Shift).filter(Shift.status == "open")
    if job_mode in ("offline", "online"):
        query = query.filter(Shift.job_mode == job_mode)

    shifts = query.order_by(Shift.is_urgent_sos.desc(), Shift.id.desc()).all()

    loc_term = (q_location or "").strip().lower()
    need_term = (q_needed or "").strip().lower()

    needed_matches = []
    other_shifts = []

    for s in shifts:
        serialized = serialize_shift(s, db)
        loc_match = (not loc_term) or (loc_term in (s.location or "").lower())
        need_match = (not need_term) or (
            need_term in (s.title or "").lower()
            or need_term in (s.category or "").lower()
            or need_term in (s.description or "").lower()
        )
        if (loc_term or need_term) and loc_match and need_match:
            needed_matches.append(serialized)
        else:
            other_shifts.append(serialized)

    return {
        "needed_shifts": needed_matches,
        "other_shifts": other_shifts,
        "shifts": needed_matches + other_shifts,
    }

@router.get("/my-posted")
def my_posted_shifts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != "shopkeeper":
        raise HTTPException(status_code=403, detail="Only shops can view their posted vacancies.")
    expire_past_shifts(db)
    shifts = db.query(Shift).filter(Shift.shopkeeper_id == current_user.id).order_by(Shift.id.desc()).all()
    result = []
    for s in shifts:
        item = serialize_shift(s, db)
        apps = db.query(ShiftApplication).filter(ShiftApplication.shift_id == s.id).all()
        item["applicants"] = [
            {
                "application_id": a.id,
                "student_id": a.student.id,
                "student_name": a.student.name,
                "student_phone": a.student.phone,
                "masked_phone": mask_phone(a.student.phone),
                "institution_type": a.student.institution_type or "Student",
                "skills": a.student.skills or "General Work",
                "kyc_verified": a.student.kyc_verified,
                "rating": round(a.student.rating, 1),
                "note": a.note,
                "screening_note": a.screening_note or "",
                "status": a.status,
            }
            for a in apps
        ]
        result.append(item)
    return {"shifts": result}

@router.post("/applications/{app_id}/screening-note")
def save_screening_note(
    app_id: int,
    payload: ScreeningNoteRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    app = db.query(ShiftApplication).filter(ShiftApplication.id == app_id).first()
    if not app or app.shift.shopkeeper_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied: This applicant belongs to another shop.")
    app.screening_note = payload.screening_note.strip()
    db.commit()
    return {"message": "Screening remark saved!"}

@router.get("/my-student-shifts")
def my_student_shifts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != "student":
        raise HTTPException(status_code=403, detail="Only students can view their applications.")
    expire_past_shifts(db)
    apps = db.query(ShiftApplication).filter(ShiftApplication.student_id == current_user.id).order_by(ShiftApplication.id.desc()).all()
    result = []
    for a in apps:
        s_data = serialize_shift(a.shift, db)
        s_data["application_status"] = a.status
        s_data["screening_note"] = a.screening_note
        if a.status != "accepted":
            s_data["start_otp"] = None
        result.append(s_data)
    return {"my_shifts": result}

@router.post("/{shift_id}/apply")
def apply_for_shift(
    shift_id: int,
    payload: ApplyShiftRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    expire_past_shifts(db)
    if current_user.role != "student":
        raise HTTPException(status_code=403, detail="Only registered students can apply.")
    if not current_user.registration_completed:
        raise HTTPException(status_code=403, detail="Registration is mandatory first.")
    if not current_user.registration_fee_paid:
        raise HTTPException(status_code=402, detail="Please activate your ₹100 student pass first.")
    if not current_user.kyc_verified:
        raise HTTPException(status_code=403, detail="Mandatory KYC required before applying.")

    shift = db.query(Shift).filter(Shift.id == shift_id, Shift.status == "open").first()
    if not shift:
        raise HTTPException(status_code=404, detail="This vacancy has already been filled or closed.")

    existing = db.query(ShiftApplication).filter(
        ShiftApplication.shift_id == shift_id,
        ShiftApplication.student_id == current_user.id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="You have already applied for this vacancy.")

    app = ShiftApplication(
        shift_id=shift_id,
        student_id=current_user.id,
        note=payload.note or "Available and ready."
    )
    db.add(app)
    db.commit()
    total_apps = db.query(ShiftApplication).filter(ShiftApplication.shift_id == shift_id).count()
    return {
        "message": f"Application sent! ({total_apps} student(s) applied). Vacancy stays open until merchant approves a candidate."
    }

@router.post("/applications/{app_id}/accept")
def accept_applicant(
    app_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    app = db.query(ShiftApplication).filter(ShiftApplication.id == app_id).first()
    if not app or app.shift.shopkeeper_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied: This shift belongs to another shop.")
    if app.shift.status != "open":
        raise HTTPException(status_code=400, detail="Another candidate was already approved for this vacancy.")

    otp_code = f"{random.randint(1000, 9999)}"
    app.status = "accepted"
    app.shift.status = "assigned"
    app.shift.assigned_student_id = app.student_id
    app.shift.start_otp = otp_code

    others = db.query(ShiftApplication).filter(
        ShiftApplication.shift_id == app.shift_id,
        ShiftApplication.id != app.id
    ).all()
    for o in others:
        o.status = "rejected"

    db.commit()
    return {
        "message": "Candidate approved! Vacancy is now closed to new student applications.",
        "start_otp": otp_code,
    }

@router.post("/{shift_id}/verify-arrival-otp")
def verify_arrival_otp(
    shift_id: int,
    payload: VerifyOtpRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    shift = db.query(Shift).filter(Shift.id == shift_id).first()
    if not shift:
        raise HTTPException(status_code=404, detail="Shift not found.")
    if shift.assigned_student_id != current_user.id:
        raise HTTPException(status_code=403, detail="Data isolation block: Only the assigned student can verify OTP.")
    if shift.start_otp != payload.otp.strip():
        raise HTTPException(status_code=400, detail="Invalid 4-digit OTP.")
    shift.status = "in_progress"
    db.commit()
    return {"message": "OTP verified! Shift/work is now active."}

@router.post("/{shift_id}/complete")
def complete_shift(
    shift_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    shift = db.query(Shift).filter(Shift.id == shift_id, Shift.shopkeeper_id == current_user.id).first()
    if not shift:
        raise HTTPException(status_code=403, detail="Access denied: Only the owning shop can complete this shift.")
    shift.status = "completed"
    if shift.assigned_student:
        shift.assigned_student.wallet_balance = (shift.assigned_student.wallet_balance or 0.0) + float(shift.pay_amount)
        record_tx(
            db,
            shift.assigned_student.id,
            "credit",
            f"Shift Payout: {shift.title}",
            float(shift.pay_amount),
            "pocketshift@payouts",
        )
    db.commit()
    return {"message": "Completed! Student's Pocket UPI Wallet has been credited."}
