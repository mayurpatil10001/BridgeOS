"""AI Service — Claude API integration with OpenRouter fallback.

Tries Anthropic SDK first. If that fails or has no key, automatically
routes through OpenRouter (OpenAI-compatible API) to reach Claude.
"""

import json
import re
from typing import Optional
import anthropic
import httpx
from app.config import settings


# ── Helper: check which AI backend is available ─────────────────

def _has_anthropic_key() -> bool:
    return bool(
        settings.ANTHROPIC_API_KEY
        and settings.ANTHROPIC_API_KEY != "your_anthropic_key_here"
    )


def _has_openrouter_key() -> bool:
    return bool(settings.OPENROUTER_API_KEY)


# ── OpenRouter call (OpenAI-compatible) ─────────────────────────

async def _call_openrouter(
    messages: list[dict],
    system: str = "",
    max_tokens: int = 2000,
) -> str:
    """Call OpenRouter's OpenAI-compatible API as fallback."""
    headers = {
        "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": settings.FRONTEND_URL,
        "X-Title": "BridgeOS",
    }

    payload = {
        "model": "anthropic/claude-sonnet-4-20250514",
        "max_tokens": max_tokens,
        "messages": messages,
    }
    if system:
        payload["messages"] = [{"role": "system", "content": system}] + messages

    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json=payload,
        )
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]


# ── Anthropic call ──────────────────────────────────────────────

async def _call_anthropic(
    messages: list[dict],
    system: str = "",
    max_tokens: int = 2000,
) -> str:
    """Call Anthropic's native API."""
    client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)

    kwargs = {
        "model": "claude-sonnet-4-20250514",
        "max_tokens": max_tokens,
        "messages": messages,
    }
    if system:
        kwargs["system"] = system

    message = await client.messages.create(**kwargs)
    return message.content[0].text


# ── Unified AI call with auto-fallback ──────────────────────────

async def _call_ai(
    messages: list[dict],
    system: str = "",
    max_tokens: int = 2000,
) -> str:
    """Try Anthropic first → fall back to OpenRouter → fall back to None.
    
    Returns the response text, or raises an exception if both fail.
    """
    # Attempt 1: Anthropic direct
    if _has_anthropic_key():
        try:
            result = await _call_anthropic(messages, system, max_tokens)
            print("🤖 AI response via Anthropic")
            return result
        except Exception as e:
            print(f"⚠️  Anthropic failed: {e}. Trying OpenRouter...")

    # Attempt 2: OpenRouter fallback
    if _has_openrouter_key():
        try:
            result = await _call_openrouter(messages, system, max_tokens)
            print("🤖 AI response via OpenRouter")
            return result
        except Exception as e:
            print(f"⚠️  OpenRouter also failed: {e}")
            raise

    raise RuntimeError("No AI API key configured (neither Anthropic nor OpenRouter)")


# ── Scheme Matching ─────────────────────────────────────────────

async def match_schemes_ai(
    citizen_profile: dict, filtered_schemes: list[dict]
) -> list[dict]:
    """Use AI to rank and match schemes to a citizen profile.
    
    Tries Anthropic → OpenRouter → rule-based fallback.
    """
    if not _has_anthropic_key() and not _has_openrouter_key():
        return _rule_based_scoring(citizen_profile, filtered_schemes)

    schemes_json = json.dumps(filtered_schemes, default=str, indent=2)
    profile_json = json.dumps(citizen_profile, default=str, indent=2)

    prompt = f"""Given this citizen profile:
{profile_json}

And these available government schemes:
{schemes_json}

Return the top 10 most relevant schemes as a JSON array:
[{{"scheme_id": "uuid", "match_score": 0.0-1.0, "reason": "simple language explanation"}}]

Rules:
- match_score should be between 0.0 and 1.0
- reason should be in simple, non-bureaucratic language
- Consider age, gender, income, occupation, state, BPL status, and special categories
- Respond ONLY with the JSON array, nothing else."""

    try:
        response_text = await _call_ai(
            messages=[{"role": "user", "content": prompt}],
            max_tokens=2000,
        )

        response_text = response_text.strip()
        # Extract JSON array from response
        json_match = re.search(r'\[.*\]', response_text, re.DOTALL)
        if json_match:
            results = json.loads(json_match.group())
            return results[:10]
        else:
            return json.loads(response_text)[:10]

    except Exception as e:
        print(f"⚠️  AI matching failed: {e}. Falling back to rule-based.")
        return _rule_based_scoring(citizen_profile, filtered_schemes)


# ── Chat ────────────────────────────────────────────────────────

async def chat(
    message: str,
    language: str,
    session_history: list[dict],
    citizen_profile: Optional[dict] = None,
) -> dict:
    """AI chat with civic assistant. Anthropic → OpenRouter → fallback.
    
    Args:
        message: User's message
        language: Language code (en, hi, ta, bn, te)
        session_history: Previous messages [{role, content}]
        citizen_profile: Optional citizen context
        
    Returns:
        {reply_text, schemes, updated_history}
    """
    lang_map = {
        "en": "English",
        "hi": "Hindi",
        "ta": "Tamil",
        "bn": "Bengali",
        "te": "Telugu",
    }
    lang_name = lang_map.get(language, "English")

    profile_context = ""
    if citizen_profile:
        profile_context = f"""
The citizen's profile:
- Name: {citizen_profile.get('name', 'Unknown')}
- State: {citizen_profile.get('state', 'Unknown')}
- District: {citizen_profile.get('district', 'Unknown')}
- Age: {citizen_profile.get('age', 'Unknown')}
- Gender: {citizen_profile.get('gender', 'Unknown')}
- Income Range: {citizen_profile.get('income_range', 'Unknown')}
- BPL Status: {citizen_profile.get('bpl_status', False)}
- Occupation: {citizen_profile.get('occupation', 'Unknown')}
- Special Categories: {citizen_profile.get('special_categories', [])}
"""

    system_prompt = f"""You are BridgeOS, a civic access assistant for Indian citizens.
Help citizens understand what government schemes, rights, and opportunities they are entitled to.
Always respond in {lang_name}. Use simple, non-bureaucratic language a rural citizen can understand.
When recommending schemes, include them as: [SCHEMES: [{{"scheme_id": "id", "name": "name", "reason": "reason"}}]]
Be warm, supportive, and encouraging.
{profile_context}"""

    if not _has_anthropic_key() and not _has_openrouter_key():
        fallback_reply = _get_fallback_response(message, language)
        updated_history = session_history + [
            {"role": "user", "content": message},
            {"role": "assistant", "content": fallback_reply},
        ]
        return {
            "reply_text": fallback_reply,
            "schemes": [],
            "updated_history": updated_history,
        }

    try:
        messages = []
        for msg in session_history:
            messages.append({"role": msg["role"], "content": msg["content"]})
        messages.append({"role": "user", "content": message})

        reply_text = await _call_ai(
            messages=messages,
            system=system_prompt,
            max_tokens=1500,
        )

        # Extract [SCHEMES: ...] block
        schemes = []
        scheme_match = re.search(
            r'\[SCHEMES:\s*(\[.*?\])\]', reply_text, re.DOTALL
        )
        if scheme_match:
            try:
                schemes = json.loads(scheme_match.group(1))
            except json.JSONDecodeError:
                pass
            reply_text = re.sub(
                r'\[SCHEMES:\s*\[.*?\]\]', '', reply_text, flags=re.DOTALL
            ).strip()

        updated_history = session_history + [
            {"role": "user", "content": message},
            {"role": "assistant", "content": reply_text},
        ]

        return {
            "reply_text": reply_text,
            "schemes": schemes,
            "updated_history": updated_history,
        }

    except Exception as e:
        print(f"⚠️  AI chat failed: {e}")
        fallback_reply = _get_fallback_response(message, language)
        updated_history = session_history + [
            {"role": "user", "content": message},
            {"role": "assistant", "content": fallback_reply},
        ]
        return {
            "reply_text": fallback_reply,
            "schemes": [],
            "updated_history": updated_history,
        }


# ── Fallback: Rule-based scoring ────────────────────────────────

def _rule_based_scoring(
    citizen_profile: dict, schemes: list[dict]
) -> list[dict]:
    """Fallback rule-based scheme scoring when AI is unavailable."""
    results = []
    for scheme in schemes:
        score = 0.5
        reasons = []
        criteria = scheme.get("eligibility_criteria") or {}

        # BPL match
        if citizen_profile.get("bpl_status") and "bpl" in (
            criteria.get("special", []) or []
        ):
            score += 0.2
            reasons.append("BPL eligible")

        # Gender match
        gender_filter = scheme.get("gender_filter") or criteria.get("gender")
        if gender_filter and gender_filter == citizen_profile.get("gender"):
            score += 0.1
            reasons.append(f"Designed for {gender_filter}")
        elif not gender_filter:
            score += 0.05

        # State match
        states = scheme.get("states") or criteria.get("states", [])
        if "all" in (states or []) or citizen_profile.get("state") in (states or []):
            score += 0.1
            reasons.append("Available in your state")

        # Occupation match
        occupations = criteria.get("occupation", [])
        if "all" in (occupations or []) or citizen_profile.get("occupation") in (
            occupations or []
        ):
            score += 0.1
            reasons.append("Matches your occupation")

        # Special categories
        citizen_specials = set(citizen_profile.get("special_categories", []) or [])
        scheme_specials = set(criteria.get("special", []) or [])
        overlap = citizen_specials & scheme_specials
        if overlap:
            score += 0.15 * len(overlap)
            reasons.append(f"Matches: {', '.join(overlap)}")

        score = min(score, 1.0)

        results.append({
            "scheme_id": str(scheme.get("id", "")),
            "match_score": round(score, 2),
            "reason": ". ".join(reasons) if reasons else "General eligibility match",
        })

    results.sort(key=lambda x: x["match_score"], reverse=True)
    return results[:10]


# ── Fallback: Static response ───────────────────────────────────

def _get_fallback_response(message: str, language: str) -> str:
    """Fallback response when AI is unavailable."""
    responses = {
        "en": (
            "I'm BridgeOS, your civic access assistant. I can help you find "
            "government schemes, jobs, and legal rights. Currently running in "
            "offline mode — please try again later for AI-powered responses. "
            "You can still browse schemes on the Discover page."
        ),
        "hi": (
            "मैं BridgeOS हूँ, आपका नागरिक सहायक। मैं आपको सरकारी योजनाएं, "
            "नौकरियां और कानूनी अधिकार खोजने में मदद कर सकता हूँ। फिलहाल "
            "ऑफलाइन मोड में चल रहा हूँ — AI सहायता के लिए बाद में प्रयास करें।"
        ),
        "ta": (
            "நான் BridgeOS, உங்கள் குடிமை உதவியாளர். அரசு திட்டங்கள், "
            "வேலைகள் மற்றும் சட்ட உரிமைகளைக் கண்டறிய உதவ முடியும்."
        ),
        "bn": (
            "আমি BridgeOS, আপনার নাগরিক সহায়ক। সরকারি প্রকল্প, "
            "চাকরি এবং আইনি অধিকার খুঁজে পেতে সাহায্য করতে পারি।"
        ),
        "te": (
            "నేను BridgeOS, మీ పౌర సహాయకుడిని। ప్రభుత్వ పథకాలు, "
            "ఉద్యోగాలు మరియు చట్టపరమైన హక్కులను కనుగొనడంలో సహాయం చేయగలను."
        ),
    }
    return responses.get(language, responses["en"])
