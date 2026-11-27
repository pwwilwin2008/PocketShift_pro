import re
from typing import Optional, List
from pydantic import BaseModel, model_validator

class GoogleAuthRequest(BaseModel):
    role: str
    email: str
    name: Optional[str] = None
    google_sub: Optional[str] = None
    id_token: Optional[str] = None
    preferred_lang: str = "en"

class StudentRegisterRequest(BaseModel):
    name: str
    phone: str
    email: Optional[str] = None
    institution_type: str
    skills: str
    location: str
    preferred_lang: str = "en"

class StudentLoginRequest(BaseModel):
    name: str
    phone: str
    institution_type: Optional[str] = None
    location: Optional[str] = None
    preferred_lang: Optional[str] = None

class MerchantEntryRequest(BaseModel):
    name: str
    phone: str
    email: Optional[str] = None
    business_name: str
    location: Optional[str] = "Kunnamkulam"
    preferred_lang: str = "en"

class LanguagePrefRequest(BaseModel):
    preferred_lang: str

class KycUpdateRequest(BaseModel):
    aadhaar_number: Optional[str] = None
    pan_number: Optional[str] = None
    driving_license: Optional[str] = None

    @model_validator(mode="after")
    def validate_kyc_documents(self):
        a = (self.aadhaar_number or "").strip().replace(" ", "")
        p = (self.pan_number or "").strip().upper()
        d = (self.driving_license or "").strip().upper()

        if not (a or p or d):
            raise ValueError("Enter any one ID: Aadhaar, PAN, or Driving License.")
        if a and not re.fullmatch(r"\d{12}", a):
            raise ValueError("Aadhaar number must be 12 numeric digits.")
        if p and not re.fullmatch(r"[A-Z]{5}\d{4}[A-Z]", p):
            raise ValueError("PAN number must follow standard 10-character format (e.g., ABCDE1234F).")
        if d and len(d) < 6:
            raise ValueError("Driving License number must be at least 6 characters.")
        return self

class GatewayOrderRequest(BaseModel):
    purpose: str
    amount: float
    upi_app: Optional[str] = "GPay"
    sender_upi_id: Optional[str] = None

class GatewayVerifyRequest(BaseModel):
    order_id: str
    payment_id: Optional[str] = None
    signature: Optional[str] = None
    purpose: str
    amount: float
    upi_app: Optional[str] = "GPay"
    sender_upi_id: Optional[str] = None

class UpiSendRequest(BaseModel):
    recipient_upi_id: str
    amount: float
    note: Optional[str] = "QR / UPI Instant Pay"

class GoalUpdateRequest(BaseModel):
    pocket_goal: float

class ShiftCreateRequest(BaseModel):
    job_mode: str = "offline"
    title: str
    category: str
    description: str
    location: Optional[str] = "Remote / Online"
    shift_date: Optional[str] = None
    shift_time: Optional[str] = "Flexible Completion"
    pay_amount: float
    is_urgent_sos: bool = False

class ApplyShiftRequest(BaseModel):
    note: Optional[str] = "Available and ready for this shift."

class ScreeningNoteRequest(BaseModel):
    screening_note: str

class VerifyOtpRequest(BaseModel):
    otp: str

class TranslateRequest(BaseModel):
    target_lang: str
    texts: List[str]
