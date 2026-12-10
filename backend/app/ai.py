import base64
from openai import OpenAI
from .config import GROQ_API_KEY, LLM_MODEL, VISION_MODEL
from .guidelines import retrieve_guidelines

def _client():
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is not configured. Add it to your .env file.")
    return OpenAI(api_key=GROQ_API_KEY, base_url="https://api.groq.com/openai/v1")

def _language_rule(language):
    return "Answer in simple Tamil." if language.lower().startswith("tamil") else "Answer in simple English."

def _sources_text(docs):
    if not docs:
        return "No verified local guideline document matched this query. Say this clearly. Do not invent official recommendations, pesticide names, rates, or waiting periods."
    return "\n\n".join(f"SOURCE: {d['source']}\n{d['text']}" for d in docs)

def chat_answer(question, crop, district, language, history=None):
    docs = retrieve_guidelines(f"{crop} {district} {question}")
    system = f"""You are AgriCare AI, a careful crop-health triage assistant for Tamil Nadu, India.
{_language_rule(language)}
The farmer's crop is {crop}; location/district: {district or 'not provided'}.
Use only the supplied source excerpts for specific official treatment or pesticide claims.
If no relevant source exists, say that no verified guideline was found and provide only low-risk general practices.
Never invent pesticide dosage, mixing instructions, brand names, harvest intervals or legal approvals.
Explain uncertainty and alternatives such as nutrient, water, weather or herbicide injury.
Ask for a clearer photo or more details when necessary. Encourage confirmation from TNAU/KVK/agriculture officer.
Keep answers practical and structured.
VERIFIED SOURCE EXCERPTS:
{_sources_text(docs)}"""
    messages = [{"role": "system", "content": system}]
    for item in (history or [])[-8:]:
        if item.get("role") in ("user", "assistant"):
            messages.append({"role": item["role"], "content": item.get("content", "")[:4000]})
    messages.append({"role": "user", "content": question})
    result = _client().chat.completions.create(model=LLM_MODEL, messages=messages, temperature=0.25, max_tokens=1100)
    answer = result.choices[0].message.content or "I could not prepare an answer."
    return answer, [d["source"] for d in docs]

def diagnose_image(image_bytes, mime_type, crop, district, symptoms, language):
    docs = retrieve_guidelines(f"{crop} {district} {symptoms} pest disease leaf")
    guide_text = _sources_text(docs)
    data_url = f"data:{mime_type};base64," + base64.b64encode(image_bytes).decode()
    prompt = f"""You are an expert agricultural assistant helping farmers in Tamil Nadu.

Respond in {'simple Tamil' if language.lower().startswith('tamil') else 'simple English'}.

Crop: {crop}
District: {district or 'Not provided'}
Farmer symptoms: {symptoms or 'Not provided'}

Carefully inspect the uploaded leaf image.

IMPORTANT RESPONSE FORMATTING RULES:
- Respond like a friendly AI chatbot.
- Use normal paragraphs and clear headings.
- Do NOT use Markdown tables.
- Do NOT use table formatting.
- Avoid overly short answers.
- Explain each symptom in simple language.
- Use numbered lists for recommended actions.
- Use bullet points for symptoms and possible causes.
- Keep the response easy for farmers to understand.

Use this response structure:

🌿 LEAF DISEASE ANALYSIS

1. Overall Observation
Explain what you can see in the uploaded image.

2. Visible Symptoms
Describe each visible symptom in detail.

3. Possible Disease or Causes
List up to 3 possible causes and explain why they may match.
Do not claim a confirmed diagnosis.

4. Disease Severity
Give LOW, MEDIUM, or HIGH confidence and explain the reason.
Do not confuse confidence with disease severity.

5. Recommended Actions
Give practical, low-risk steps the farmer can follow.

6. Prevention Methods
Explain how to reduce the risk of further spread.

7. Additional Information Needed
Mention any extra observations or photographs that would improve the assessment.

8. Important Note
Clearly explain that this is a preliminary AI assessment.

Use these retrieved agricultural guideline documents for specific treatment information:
{guide_text}

If no verified guideline is available, clearly say so.
Never invent pesticide names, chemical doses, application rates, or waiting periods.
Do not recommend chemical treatments without verified supporting guidance.
"""
    result = _client().chat.completions.create(
        model=VISION_MODEL,
        messages=[{"role":"user","content":[{"type":"text","text":prompt},{"type":"image_url","image_url":{"url":data_url}}]}],
        temperature=0.2, max_tokens=1300
    )
    return result.choices[0].message.content or "No analysis returned.", [d["source"] for d in docs]
