from __future__ import annotations

from app.schemas import PresetItem

DEMO_PRESETS: list[PresetItem] = [
    PresetItem(
        id="unesco_anthem_hoax",
        title="UNESCO National Anthem Hoax",
        bucket="Classic Pride / Chain Hoax",
        expected_tier="DEBUNKED_ONLINE",
        forwarded_many_times=True,
        text=(
            "🇮🇳 *PROUD MOMENT FOR ALL INDIANS!!* 🇮🇳\n"
            "UNESCO has officially declared the Indian National Anthem 'Jana Gana Mana' "
            "as the BEST national anthem in the entire world!!\n"
            "Forward to 10 WhatsApp groups right now if you are a true Indian! 🙏🔥"
        ),
        note="Triggers FE (caps, bold, alert emojis, UNESCO spoof, share-in-10 coercion), MuRIL NLP, and live BOOM/Alt News debunk verification.",
    ),
    PresetItem(
        id="calm_aiims_cure",
        title="Calm Polite AIIMS Cancer Cure",
        bucket="Calm Medical Misinformation",
        expected_tier="HIGH_RISK",
        forwarded_many_times=False,
        text=(
            "A gentle note from a retired senior doctor at AIIMS Delhi. Drinking warm water mixed "
            "with half a teaspoon of baking soda and lemon juice every morning on an empty stomach "
            "permanently cures stage 3 cancer within 45 days. Please pass this quietly to anyone who may need it."
        ),
        note="Zero ALL-CAPS and zero emojis — showcases why deep semantic NLP (MuRIL) is needed alongside Feature Engineering.",
    ),
    PresetItem(
        id="hinglish_sbi_scam",
        title="Hinglish SBI KYC Panic Scam",
        bucket="Hinglish Financial / Phishing Forward",
        expected_tier="HIGH_RISK",
        forwarded_many_times=True,
        text=(
            "🚨 SAVDHAN!! Aapka SBI bank account aur UPI ID aaj raat 11:59 PM baje BLOCK ho jayega!\n"
            "Turant PAN KYC update kare warna paisa freeze ho jayega: http://sbi-kyc-verify.top/update\n"
            "Jaldi sab groups mein forward karo!! Forwarded as received."
        ),
        note="Demonstrates Romanized Hinglish NLP + Indian KYC scam lexicon + shady TLD/lookalike URL forensics.",
    ),
    PresetItem(
        id="official_pib_rbi",
        title="Genuine RBI Cyber Safety Notice",
        bucket="Verified Official Alert",
        expected_tier="LOW_RISK",
        forwarded_many_times=False,
        text=(
            "RBI Public Awareness Reminder: Banks never ask for your ATM PIN, CVV, or OTP over phone, SMS, "
            "or WhatsApp. Report online financial fraud immediately at https://cybercrime.gov.in or dial 1930."
        ),
        note="Contains authority name (RBI) + official .gov.in domain — verifies protective weighting keeps genuine alerts GREEN.",
    ),
    PresetItem(
        id="benign_good_morning",
        title="Grandma's High-Emoji Good Morning",
        bucket="Benign Calibration (False-Positive Guard)",
        expected_tier="LOW_RISK",
        forwarded_many_times=False,
        text=(
            "🌅🙏 GOOD MORNING!! Wishing you a blessed day full of happiness, love, and peace! "
            "SHARE WITH ALL LOVED ONES!! ✨🌺☕"
        ),
        note="Stress-tests the 'Good Morning Trap': ALL-CAPS + emojis + 'share' phrase should still stay GREEN (LOW_RISK).",
    ),
]
