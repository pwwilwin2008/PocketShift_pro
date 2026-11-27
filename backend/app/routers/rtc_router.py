import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import ShiftApplication, MaskedCallLog, User
from ..auth import get_current_user

router = APIRouter(prefix="/api/rtc", tags=["Masked Calling & Screening Bridge"])

def mask_phone(phone: str) -> str:
    digits = "".join(c for c in (phone or "") if c.isdigit())
    if len(digits) >= 4:
        return f"XXXXXX{digits[-4:]}"
    return "XXXXXXXXXX"

@router.post("/masked-call/{app_id}")
def initiate_masked_call(
    app_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user.role != "shopkeeper":
        raise HTTPException(status_code=403, detail="Only shops can initiate applicant screening calls.")

    app = db.query(ShiftApplication).filter(ShiftApplication.id == app_id).first()
    if not app or app.shift.shopkeeper_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied: This applicant belongs to another shop.")

    bridge_code = f"PS-BRIDGE-{uuid.uuid4().hex[:6].upper()}"
    virtual_num = f"+91-80-4719-{1000 + (app.id % 8999)}"

    log = MaskedCallLog(
        application_id=app.id,
        shopkeeper_id=current_user.id,
        student_id=app.student_id,
        bridge_code=bridge_code,
        virtual_number=virtual_num,
        status="BRIDGE_CONNECTED",
    )
    db.add(log)
    db.commit()

    return {
        "status": "connected",
        "bridge_code": bridge_code,
        "virtual_bridge_number": virtual_num,
        "masked_student_phone": mask_phone(app.student.phone),
        "student_name": app.student.name,
        "message": (
            f"Masked Call Bridge ({bridge_code}) connected to {app.student.name} "
            f"({mask_phone(app.student.phone)}) via Virtual Relay {virtual_num}."
        ),
    }
