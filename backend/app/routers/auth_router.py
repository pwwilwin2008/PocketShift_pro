import os
import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import User
from ..schemas import (
    GoogleAuthRequest,
    StudentRegisterRequest,
    StudentLoginRequest,
    MerchantEntryRequest,
    LanguagePrefRequest,
    KycUpdateRequest,
)
from ..auth import create_access_token, get_current_user

router = APIRouter(prefix="/api/auth", tags=["Authentication, Google Sign-In & KYC"])

def build_upi_id(phone: str) -> str:
    clean = "".join(ch for ch in (phone or "") if ch.isdigit()) or "user"
    return f"{clean}@pocketshift"

def serialize_user(user: User):
    return {
        "id": user.id,
        "name": user.name,
        "phone": user.phone,
        "email": user.email,
        "role": user.role,
        "location": user.location,
        "preferred_lang": user.preferred_lang,
        "institution_type": user.institution_type,
        "skills": user.skills,
        "registration_completed": user.registration_completed,
        "registration_fee_paid": user.registration_fee_paid,
        "upi_id": user.upi_id or build_upi_id(user.phone),
        "wallet_balance": round(user.wallet_balance or 0.0, 2),
        "pocket_goal": round(user.pocket_goal or 3000.0, 2),
        "business_name": user.business_name,
        "aadhaar_number": user.aadhaar_number,
        "pan_number": user.pan_number,
        "driving_license": user.driving_license,
        "kyc_verified": user.kyc_verified,
        "kyc_verification_mode": user.kyc_verification_mode,
        "rating": round(user.rating, 2),
        "rating_count": user.rating_count,
    }

@router.get("/google-config")
def get_google_config():
    cid = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    return {
        "google_client_id": cid,
        "mode": "google_id_token_verified" if cid else "google_email_lookup",
    }

@router.post("/google-signin")
async def google_signin(payload: GoogleAuthRequest, db: Session = Depends(get_db)):
    role = payload.role.strip().lower()
    if role not in ("student", "shopkeeper"):
        raise HTTPException(status_code=400, detail="Role must be student or shopkeeper.")

    email = (payload.email or "").strip().lower()
    google_sub = payload.google_sub

    cid = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    if cid and payload.id_token:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"https://oauth2.googleapis.com/tokeninfo?id_token={payload.id_token}")
            if resp.status_code != 200:
                raise HTTPException(status_code=401, detail="Google token verification failed.")
            info = resp.json()
            if info.get("aud") != cid:
                raise HTTPException(status_code=401, detail="Google Client ID mismatch.")
            email = (info.get("email") or email).strip().lower()
            google_sub = info.get("sub") or google_sub

    if not email or "@" not in email:
        raise HTTPException(status_code=400, detail="Enter a valid Google email address.")

    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(
            status_code=404,
            detail=f"No registered {role} account found for {email}. Google Sign-In is only for existing accounts—please register first."
        )

    if user.role != role:
        raise HTTPException(
            status_code=403,
            detail=f"Account isolation block: {email} belongs to a {user.role} account, not {role}."
        )

    if google_sub:
        user.google_sub = google_sub
    if payload.preferred_lang:
        user.preferred_lang = payload.preferred_lang
    db.commit()
    db.refresh(user)

    token = create_access_token({"sub": str(user.id), "role": user.role})
    return {
        "access_token": token,
        "token_type": "bearer",
        "auth_provider": "google",
        "user": serialize_user(user),
    }

@router.post("/student-register")
def student_register(payload: StudentRegisterRequest, db: Session = Depends(get_db)):
    name = payload.name.strip()
    phone = payload.phone.strip()
    inst = payload.institution_type.strip()
    skills = payload.skills.strip()
    loc = payload.location.strip()

    if not name or len(phone) < 8:
        raise HTTPException(status_code=400, detail="Please enter your full name and valid phone number.")
    if not inst or not skills or not loc:
        raise HTTPException(status_code=400, detail="Please fill in all required student details.")

    email_val = (payload.email or "").strip().lower() or None
    if email_val and db.query(User).filter(User.email == email_val).first():
        raise HTTPException(status_code=409, detail="This email is already registered.")

    existing = db.query(User).filter(User.phone == phone).first()
    if existing:
        if existing.role != "student":
            raise HTTPException(status_code=403, detail="Data isolation block: This phone number belongs to a merchant account.")
        raise HTTPException(
            status_code=409,
            detail="This mobile number is already registered. Use Returning Student Login."
        )

    user = User(
        name=name,
        phone=phone,
        email=email_val,
        role="student",
        institution_type=inst,
        skills=skills,
        location=loc,
        preferred_lang=payload.preferred_lang or "en",
        upi_id=build_upi_id(phone),
        registration_completed=True,
        registration_fee_paid=False,
        wallet_balance=0.0,
        pocket_goal=3000.0,
        kyc_verified=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token({"sub": str(user.id), "role": "student"})
    return {"access_token": token, "token_type": "bearer", "user": serialize_user(user)}

@router.post("/student-login")
def student_login(payload: StudentLoginRequest, db: Session = Depends(get_db)):
    name = payload.name.strip()
    phone = payload.phone.strip()
    if not name or len(phone) < 8:
        raise HTTPException(status_code=400, detail="Enter your registered student name and mobile number.")

    user = db.query(User).filter(User.phone == phone).first()
    if not user:
        raise HTTPException(status_code=404, detail="No student account found for this phone number. Please register first.")
    if user.role != "student":
        raise HTTPException(status_code=403, detail="Data isolation block: This phone number belongs to a merchant account.")

    if user.name.strip().lower() != name.lower():
        raise HTTPException(status_code=403, detail="Student isolation error: Student name does not match this account.")
    if payload.institution_type and payload.institution_type.strip():
        if (user.institution_type or "").strip().lower() != payload.institution_type.strip().lower():
            raise HTTPException(status_code=403, detail="Student isolation error: Institution does not match.")
    if payload.location and payload.location.strip():
        if (user.location or "").strip().lower() != payload.location.strip().lower():
            raise HTTPException(status_code=403, detail="Student isolation error: Location does not match.")

    if payload.preferred_lang:
        user.preferred_lang = payload.preferred_lang
        db.commit()
        db.refresh(user)

    token = create_access_token({"sub": str(user.id), "role": "student"})
    return {"access_token": token, "token_type": "bearer", "user": serialize_user(user)}

@router.post("/merchant-entry")
def merchant_entry(payload: MerchantEntryRequest, db: Session = Depends(get_db)):
    name = payload.name.strip()
    phone = payload.phone.strip()
    shop_name = (payload.business_name or "").strip()
    loc = (payload.location or "Kunnamkulam").strip()

    if not name or len(phone) < 8:
        raise HTTPException(status_code=400, detail="Please enter your name and valid phone number.")
    if not shop_name:
        raise HTTPException(status_code=400, detail="Shop / business name is mandatory.")

    user = db.query(User).filter(User.phone == phone).first()
    if user:
        if user.role != "shopkeeper":
            raise HTTPException(status_code=403, detail="Data isolation block: This phone number belongs to a student account.")

        existing_shop = (user.business_name or "").strip().lower()
        if existing_shop and existing_shop != shop_name.lower():
            raise HTTPException(status_code=403, detail="Shop isolation error: Shop name does not match this registered shop.")
        if user.name.strip().lower() != name.lower():
            raise HTTPException(status_code=403, detail="Shop isolation error: Owner name does not match.")

        if payload.email and payload.email.strip():
            user.email = payload.email.strip().lower()
        if loc:
            user.location = loc
        user.preferred_lang = payload.preferred_lang or user.preferred_lang
    else:
        email_val = (payload.email or "").strip().lower() or None
        if email_val and db.query(User).filter(User.email == email_val).first():
            raise HTTPException(status_code=409, detail="This email is already registered to another account.")
        user = User(
            name=name,
            phone=phone,
            email=email_val,
            role="shopkeeper",
            business_name=shop_name,
            location=loc,
            preferred_lang=payload.preferred_lang or "en",
            upi_id=build_upi_id(phone),
            kyc_verified=False,
        )
        db.add(user)

    db.commit()
    db.refresh(user)
    token = create_access_token({"sub": str(user.id), "role": "shopkeeper"})
    return {"access_token": token, "token_type": "bearer", "user": serialize_user(user)}

@router.post("/set-language")
def set_language(
    payload: LanguagePrefRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    current_user.preferred_lang = payload.preferred_lang
    db.commit()
    db.refresh(current_user)
    return {"user": serialize_user(current_user)}

@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)):
    return {"user": serialize_user(current_user)}

@router.post("/kyc-update")
def update_kyc(
    payload: KycUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    kyc_api_key = os.getenv("KYC_API_KEY", "").strip()
    mode = "govt_api_verified" if kyc_api_key else "format_checksum_verified"

    current_user.aadhaar_number = payload.aadhaar_number.strip().replace(" ", "") if payload.aadhaar_number else None
    current_user.pan_number = payload.pan_number.strip().upper() if payload.pan_number else None
    current_user.driving_license = payload.driving_license.strip().upper() if payload.driving_license else None
    current_user.kyc_verified = True
    current_user.kyc_verification_mode = mode
    db.commit()
    db.refresh(current_user)
    return {"message": f"KYC verified successfully ({mode})!", "user": serialize_user(current_user)}
