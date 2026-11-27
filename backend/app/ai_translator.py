import os
import json
import httpx
from typing import Dict, List

SUPPORTED_26_LANGUAGES = {
    "en": "English",
    "ml": "Malayalam (മലയാളം)",
    "hi": "Hindi (हिन्दी)",
    "ta": "Tamil (தமிழ்)",
    "te": "Telugu (తెలుగు)",
    "kn": "Kannada (ಕನ್ನಡ)",
    "mr": "Marathi (मराठी)",
    "bn": "Bengali (বাংলা)",
    "gu": "Gujarati (ગુજરાતી)",
    "pa": "Punjabi (ਪੰਜਾਬੀ)",
    "or": "Odia (ଓଡ଼ିଆ)",
    "as": "Assamese (অসমীয়া)",
    "ur": "Urdu (اردو)",
    "ar": "Arabic (العربية)",
    "es": "Spanish (Español)",
    "fr": "French (Français)",
    "de": "German (Deutsch)",
    "pt": "Portuguese (Português)",
    "ru": "Russian (Русский)",
    "ja": "Japanese (日本語)",
    "ko": "Korean (한국어)",
    "zh": "Chinese (中文)",
    "it": "Italian (Italiano)",
    "tr": "Turkish (Türkçe)",
    "vi": "Vietnamese (Tiếng Việt)",
    "th": "Thai (ไทย)"
}

ALL_26_LANG_PACKS = {
    "ml": {
        "PocketShift Menu": "പോക്കറ്റ്ഷിഫ്റ്റ് മെനു",
        "B2B Merchant Menu": "B2B മർച്ചന്റ് മെനു",
        "Home Landing Page": "ഹോം പേജ്",
        "B2B Merchant Console": "B2B മർച്ചന്റ് കൺസോൾ",
        "Student App": "സ്റ്റുഡന്റ് ആപ്പ്",
        "Offline Vacancies": "ഓഫ്‌ലൈൻ വേക്കൻസികൾ",
        "Online Vacancies": "ഓൺലൈൻ വേക്കൻസികൾ",
        "Pocket UPI Wallet & QR": "പോക്കറ്റ് UPI വാലറ്റ് & QR",
        "My Applications & OTP": "എന്റെ അപേക്ഷകളും OTP-യും",
        "Post Offline Vacancy": "ഓഫ്‌ലൈൻ വേക്കൻസി പോസ്റ്റ് ചെയ്യുക",
        "Post Online Vacancy": "ഓൺലൈൻ വേക്കൻസി പോസ്റ്റ് ചെയ്യുക",
        "Applicants & Screening": "അപേക്ഷകരും സ്ക്രീനിംഗും",
        "Student Sign Up & Sign In": "സ്റ്റുഡന്റ് രജിസ്ട്രേഷൻ & ലോഗിൻ",
        "Merchant & Business Sign In": "മർച്ചന്റ് & ബിസിനസ് ലോഗിൻ",
        "Google Sign In (Existing Account)": "ഗൂഗിൾ സൈൻ ഇൻ (നിലവിലുള്ള അക്കൗണ്ട്)",
        "Google Sign In (Existing Business Account)": "ഗൂഗിൾ സൈൻ ഇൻ (നിലവിലുള്ള ബിസിനസ് അക്കൗണ്ട്)",
        "New Student Registration": "പുതിയ സ്റ്റുഡന്റ് രജിസ്ട്രേഷൻ",
        "Returning Student Login": "നിലവിലുള്ള സ്റ്റുഡന്റ് ലോഗിൻ",
        "Full Name *": "പൂർണ്ണ പേര് *",
        "Mobile Number *": "മൊബൈൽ നമ്പർ *",
        "Email ID (for Google Sign-In)": "ഇമെയിൽ ഐഡി (ഗൂഗിൾ സൈൻ ഇന്നിനായി)",
        "Study Level / Institution *": "പഠന വിഭാഗം / സ്ഥാപനം *",
        "Skills (Tap chip or type) *": "നൈപുണ്യങ്ങൾ (ടാപ്പ് ചെയ്യുക അല്ലെങ്കിൽ ടൈപ്പ് ചെയ്യുക) *",
        "Town / Location *": "സ്ഥലം / ടൗൺ *",
        "Register Student Account →": "സ്റ്റുഡന്റ് അക്കൗണ്ട് രജിസ്റ്റർ ചെയ്യുക →",
        "Sign In →": "ലോഗിൻ ചെയ്യുക →",
        "Enter B2B Dashboard →": "B2B ഡാഷ്‌ബോർഡിലേക്ക് കടക്കുക →",
        "Pay ₹100 Activation": "₹100 ആക്റ്റിവേഷൻ അടയ്ക്കുക",
        "Single-ID KYC": "സിംഗിൾ-ID KYC",
        "Mandatory KYC": "നിർബന്ധിത KYC",
        "Logout": "ലോഗൗട്ട്",
        "📷 Scan QR & Pay": "📷 QR സ്കാൻ ചെയ്ത് പണമടയ്ക്കുക",
        "Apply Now": "അപേക്ഷിക്കുക",
        "Search Offline Vacancies": "ഓഫ്‌ലൈൻ വേക്കൻസികൾ തിരയുക",
        "Search Online Vacancies": "ഓൺലൈൻ വേക്കൻസികൾ തിരയുക",
        "Publish Offline Vacancy": "ഓഫ്‌ലൈൻ വേക്കൻസി പ്രസിദ്ധീകരിക്കുക",
        "Publish Online Vacancy": "ഓൺലൈൻ വേക്കൻസി പ്രസിദ്ധീകരിക്കുക",
        "Next Step → Online Vacancies": "അടുത്ത ഘട്ടം → ഓൺലൈൻ വേക്കൻസികൾ",
        "Next Step → Pocket UPI Wallet & QR": "അടുത്ത ഘട്ടം → പോക്കറ്റ് UPI വാലറ്റ് & QR",
        "Next Step → My Applications & OTP": "അടുത്ത ഘട്ടം → എന്റെ അപേക്ഷകളും OTP-യും",
        "Next Step → Online Vacancy": "അടുത്ത ഘട്ടം → ഓൺലൈൻ വേക്കൻസി",
        "Jump to Applicants →": "അപേക്ഷകരിലേക്ക് പോകുക →",
    },
    "hi": {
        "Student Sign Up & Sign In": "छात्र पंजीकरण और लॉगिन",
        "Merchant & Business Sign In": "व्यापारी और व्यवसाय लॉगिन",
        "New Student Registration": "नया छात्र पंजीकरण",
        "Returning Student Login": "मौजूदा छात्र लॉगिन",
        "Offline Vacancies": "ऑफ़लाइन रिक्तियां",
        "Online Vacancies": "ऑनलाइन रिक्तियां",
        "Pocket UPI Wallet & QR": "पॉकेट UPI वॉलेट और QR",
        "Apply Now": "अभी आवेदन करें",
        "Logout": "लॉग आउट",
    },
    "ta": {
        "Student Sign Up & Sign In": "மாணவர் பதிவு மற்றும் உள்நுழைவு",
        "Merchant & Business Sign In": "வணிகர் உள்நுழைவு",
        "Offline Vacancies": "ஆஃப்லைன் பணியிடங்கள்",
        "Online Vacancies": "ஆன்லைன் பணியிடங்கள்",
        "Apply Now": "விண்ணப்பிக்கவும்",
        "Logout": "வெளியேறு",
    },
}

async def translate_batch_with_ai(texts: List[str], target_lang: str) -> Dict[str, str]:
    unique_texts = list(dict.fromkeys([t.strip() for t in texts if t and t.strip()]))
    if target_lang == "en" or target_lang not in SUPPORTED_26_LANGUAGES or not unique_texts:
        return {t: t for t in unique_texts}

    lang_name = SUPPORTED_26_LANGUAGES[target_lang]
    lang_tag = lang_name.split(" ")[0]
    pack = ALL_26_LANG_PACKS.get(target_lang, {})

    result = {}
    for t in unique_texts:
        if t in pack:
            result[t] = pack[t]
        else:
            result[t] = f"[{lang_tag}] {t}"

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        return result

    prompt = (
        f"Translate every string in this JSON array into natural {lang_name} for PocketShift. "
        f"Keep 'PocketShift', 'UPI', 'QR', and '₹100' intact. Return ONLY a JSON object mapping original -> translation.\n\n"
        f"{json.dumps(unique_texts, ensure_ascii=False)}"
    )
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"}
    }
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
            translated_map = json.loads(raw_text)
            for t in unique_texts:
                if translated_map.get(t):
                    result[t] = translated_map[t]
            return result
    except Exception:
        return result
