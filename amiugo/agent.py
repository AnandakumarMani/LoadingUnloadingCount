"""Read-only local assistant. Totals always come from the query service."""

from __future__ import annotations

import re
from typing import Any

JOB_RE = re.compile(r"\b(?:D-\d+|R-[A-Z0-9]+)\b", re.IGNORECASE)
ANALYTICS_MARKERS = (
    "analytics",
    "motion",
    "deduct",
    "turnback",
    "turn back",
    "timeline",
    "held out",
    "pending",
    "why",
    "பகுப்பாய்வு",
    "இயக்கம்",
    "கழி",
    "திரும்ப",
    "நிலுவை",
    "ஏன்",
)


def wants_analytics(question: str) -> bool:
    text = question or ""
    lowered = text.lower()
    return any(marker in lowered or marker in text for marker in ANALYTICS_MARKERS)


def answer_question(question: str, language: str, summary: dict[str, Any] | None, allowed: bool) -> dict[str, Any]:
    lang = "ta" if language == "ta" else "en"
    if not allowed:
        text = (
            "இந்த அறிக்கைக்கான அனுமதி உங்களுக்கு இல்லை."
            if lang == "ta"
            else "You don’t have access to this report."
        )
        return {"answer": text, "job_id": None, "view": None}

    if summary is None:
        text = (
            "கேள்வியில் உள்ள அனுப்பீட்டைக் குறிப்பிடவும். எடுத்துக்காட்டு: D-104."
            if lang == "ta"
            else "Name the dispatch in the question, for example D-104."
        )
        return {"answer": text, "job_id": None, "view": None}

    if summary["coverage"] != "complete":
        text = (
            f"{summary['job_id']} இடைவெளியில் கேமரா கண்காணிப்பு முழுமையடையவில்லை. எண்ணிக்கையை உறுதிப்படுத்த முடியாது."
            if lang == "ta"
            else f"Camera coverage for {summary['job_id']} is incomplete. I cannot verify a count."
        )
        return {"answer": text, "job_id": summary["job_id"], "revision": summary["revision"], "view": "coverage"}

    if lang == "ta":
        parts = [
            f"{summary['job_id']} பதிப்பு {summary['revision']}: {summary['loaded']} ஏற்றப்பட்டன, {summary['unloaded']} திரும்பியன, நிகர {summary['net']}."
        ]
        if summary["expected"] is None:
            parts.append("எதிர்பார்த்த அளவு இல்லை, ஒப்பீடு செய்ய முடியாது.")
        else:
            parts.append(f"எதிர்பார்த்தது {summary['expected']}.")
            if summary["variance"] and summary["variance"] > 0:
                parts.append(f"தற்காலிக பற்றாக்குறை {summary['variance']}.")
            elif summary["variance"] and summary["variance"] < 0:
                parts.append(f"தற்காலிக உபரி {abs(summary['variance'])}.")
        if summary["pending"]:
            parts.append(f"{summary['pending']} இயக்கங்கள் மதிப்பாய்வுக்கு உள்ளன.")
        text = " ".join(parts)
    else:
        parts = [
            f"{summary['loaded']} loaded, {summary['unloaded']} returned, {summary['net']} net"
        ]
        if summary["expected"] is None:
            parts.append("against no expected quantity")
        else:
            parts.append(f"against {summary['expected']} expected")
        text = " ".join(parts) + "."
        if summary["variance"] and summary["variance"] > 0:
            text += f" The provisional shortfall is {summary['variance']}."
        elif summary["variance"] and summary["variance"] < 0:
            text += f" The provisional excess is {abs(summary['variance'])}."
        if summary["pending"]:
            text += f" {summary['pending']} movements need review."
        text += f" Revision {summary['revision']}."

    return {
        "answer": text,
        "job_id": summary["job_id"],
        "revision": summary["revision"],
        "view": "dispatch",
        "summary": summary,
    }


def answer_analytics(language: str, analytics: dict[str, Any] | None, allowed: bool) -> dict[str, Any]:
    lang = "ta" if language == "ta" else "en"
    if not allowed or analytics is None:
        return answer_question("", language, None, False)

    summary = analytics["summary"]
    if summary["coverage"] != "complete":
        return answer_question("", language, summary, True)

    deductions = analytics["deductions"]
    reasons = analytics["pending_reasons"]
    motion = analytics["motion"]
    reason_text = ", ".join(f"{item['reason']} {item['count']}" for item in reasons) or (
        "இல்லை" if lang == "ta" else "none"
    )

    if lang == "ta":
        parts = [
            f"{summary['job_id']} பதிப்பு {summary['revision']}: {deductions['loaded']} ஏற்றப்பட்டன, {deductions['returned_deducted']} திரும்பிய மூட்டைகள் கழிக்கப்பட்டன, நிகர {deductions['net']}.",
            f"நிலுவை இயக்கங்கள் எண்ணிக்கையில் சேர்க்கப்படவில்லை: {deductions['pending_held_out']} ({reason_text}).",
        ]
        if motion["available"]:
            parts.append(
                f"இயக்கப் பதிவு: {motion['observation_count']} கவனிப்புகள், {motion['track_count']} தடங்கள், {motion['turnbacks']} திரும்பிச் சென்ற இயக்கங்கள் எண்ணப்படவில்லை."
            )
        else:
            parts.append("இந்த அனுப்பீட்டிற்கு கேமரா இயக்கத் தடம் சேமிக்கப்படவில்லை. மொத்தங்கள் உறுதிசெய்யப்பட்ட பதிவேட்டிலிருந்து வருகின்றன.")
        parts.append("கண்டறிதல் ஒரு கவனிப்பு மட்டுமே. நிலையான மண்டலக் கடப்பே எண்ணிக்கையை உறுதி செய்கிறது.")
        text = " ".join(parts)
    else:
        returned = deductions["returned_deducted"]
        pending = deductions["pending_held_out"]
        parts = [
            f"{summary['job_id']} revision {summary['revision']}: {deductions['loaded']} loaded, {returned} returned {'bag' if returned == 1 else 'bags'} deducted, {deductions['net']} net.",
            f"{pending} pending {'movement is' if pending == 1 else 'movements are'} held out of the count ({reason_text}).",
        ]
        if motion["available"]:
            turnbacks = motion["turnbacks"]
            parts.append(
                f"Motion trace: {motion['observation_count']} observations across {motion['track_count']} tracks. {turnbacks} {'turnback was' if turnbacks == 1 else 'turnbacks were'} not counted."
            )
        else:
            parts.append(
                "No camera motion trace is stored for this dispatch. Totals still come from confirmed ledger events."
            )
        parts.append(analytics["rule"])
        text = " ".join(parts)

    return {
        "answer": text,
        "job_id": summary["job_id"],
        "revision": summary["revision"],
        "view": "analytics",
        "summary": summary,
        "analytics": analytics,
    }


def answer_camera_health(language: str, health: dict[str, Any]) -> dict[str, Any]:
    lang = "ta" if language == "ta" else "en"
    status = health.get("health")
    if status == "healthy":
        text = (
            f"{health['camera_id']} இணைப்பில் உள்ளது. கடைசி சட்டகம் {health.get('last_frame_utc')}."
            if lang == "ta"
            else f"{health['camera_id']} is connected. Last frame {health.get('last_frame_utc')}."
        )
    elif status == "offline":
        text = (
            f"{health['camera_id']} இந்த இடைவெளியில் ஆஃப்லைனில் இருந்தது. எண்ணிக்கையை உறுதிப்படுத்த முடியாது."
            if lang == "ta"
            else f"{health['camera_id']} was offline for this interval. I cannot verify a count."
        )
    else:
        text = (
            f"{health['camera_id']} க்கு பதிவு செய்யப்பட்ட சேனல் இணைக்கப்படவில்லை. எண்ணிக்கையை உறுதிப்படுத்த முடியாது."
            if lang == "ta"
            else f"{health['camera_id']} has no connected recorder channel. I cannot verify a count."
        )
    return {"answer": text, "camera_id": health.get("camera_id"), "health": status, "view": "coverage"}


def extract_job_id(question: str) -> str | None:
    match = JOB_RE.search(question or "")
    return match.group(0).upper() if match else None
