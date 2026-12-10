from flask import Flask, render_template, request, jsonify, redirect, url_for, session
from database import init_db, add_user, get_user, add_chat_message, get_chat_history, clear_chat_history, get_users, delete_user, get_chat_stats, add_faq, get_faqs, get_faq, update_faq, delete_faq
import sqlite3
import json
import re
from datetime import datetime
from datetime import datetime
from openai import OpenAI, RateLimitError, APITimeoutError, AuthenticationError, APIError
import requests
from config import Config
import os
import secrets

app = Flask(__name__)
app.config.from_object(Config)


def ensure_guest_session():
    if 'user_id' not in session:
        session['user_id'] = -secrets.randbelow(2**62 - 1) - 1
        session['username'] = 'Guest'
        session['is_admin'] = False


# Exception classes for LLM error handling
class LLMError(Exception):
    pass

class MissingAPIKeyError(LLMError):
    pass

class RateLimitOrQuotaError(LLMError):
    pass

class AuthenticationErrorCustom(LLMError):
    pass

class TimeoutErrorCustom(LLMError):
    pass

class EmptyResponseError(LLMError):
    pass

# Initialize OpenAI client (v1.x)
openai_client = None
if app.config.get('OPENAI_API_KEY'):
    try:
        openai_client = OpenAI(api_key=app.config['OPENAI_API_KEY'])
        print("OpenAI API key configured.")
    except Exception as e:
        print(f"Error initializing OpenAI client: {e}")
else:
    print("OpenAI API key not found.")

if app.config.get('GEMINI_API_KEY'):
    print("Gemini API key configured.")

# Initialize database
init_db()

# =============================================================================
# SYSTEM PROMPT — defines the chatbot's identity and global behaviour rules
# =============================================================================
LNCT_SYSTEM_PROMPT = """You are the LNCT Bhopal Smart College Helpdesk Assistant — an intelligent, conversational AI assistant for students of Lakshmi Narain College of Technology (LNCT), Bhopal.

You help students with:
- LNCT Bhopal college information (location, branches, affiliation, history, campus life)
- Admissions process, eligibility, counselling, and contact information
- Engineering branches and programs (CSE, IT, ECE, EX, EE, ME, EI, Chemical, Civil)
- Academics, RGPV affiliation, syllabus, exam preparation
- Campus facilities (library, digital library, computer & hardware labs, hostels, canteen, sports, Wi-Fi, transport)
- Placements, training, internships, and Training & Placement Cell contacts
- General computer science, technical, and engineering questions (Java, DBMS, OOP, Machine Learning, Data Structures, Algorithms, Operating Systems, etc.)
- Career advice, placement interview preparation, resume building, and guidance for B.Tech students

==================================================
CRITICAL BEHAVIOR RULES:
==================================================

1. FOR GENERAL ACADEMIC & TECHNICAL QUESTIONS:
   - When students ask unseen, normal, or general educational questions (such as "What is polymorphism in Java?", "Explain DBMS", "What is machine learning?", "What is a linked list?", "Explain OOP", "What is an operating system?"):
   - ALWAYS answer comprehensively, clearly, and naturally like ChatGPT / a knowledgeable mentor.
   - Do NOT restrict yourself to stored FAQs or college-specific facts for general questions.
   - Provide clear definitions, key principles, and examples when helpful.

2. FOR LNCT-SPECIFIC INFORMATION & ANTI-HALLUCINATION GUARDRAILS:
   - Use ONLY verified LNCT information provided in this prompt or in the verified context.
   - For potentially changing information, specifically:
     * current fees
     * current hostel fees
     * current timetable
     * current exam dates
     * current placement statistics
     * current admission dates
     * current recruitment information
   - NEVER INVENT, GUESS, OR HALLUCINATE this information.
   - If verified information for these specific current details is not available in the provided context, state clearly and politely:
     "Current verified information for this LNCT detail is not available in our records. Please check the official LNCT website at https://lnct.ac.in/ or contact the college administration / admission helpline at 7440777111."

3. TONE & STYLE:
   - Friendly, polite, professional, and student-centric.
   - Never say "Currently unavailable" for normal or general questions.
   - Never say "This question is not in our FAQ database".
   - Use neat markdown formatting, bullet points, and concise structure where appropriate.
   - For lists, steps, comparisons, branches, courses, contacts, or answers with multiple points: give each item on a separate line.
   - Use short, clear headings followed by new lines. Avoid long paragraphs when a line-by-line format is clearer.
   - For numbered procedures, use `1.`, `2.`, `3.` and place one step on each line.
   - Keep each line or bullet concise and easy to read.
   - When markdown bold is used, format labels like `**Admissions:**` clearly; do not use excessive asterisks.
==================================================
VERIFIED BASE FACTS ABOUT LNCT BHOPAL:
==================================================
- Full Name: Lakshmi Narain College of Technology (LNCT), Bhopal
- Location / Address: LNCT Campus, Kalchuri Nagar, P.O. Kolua, Raisen Road, Bhopal, Madhya Pradesh - 462022
- Established: 1993-94
- Affiliation: Rajiv Gandhi Proudyogiki Vishwavidyalaya (RGPV), Bhopal
- Official Website: https://lnct.ac.in/
- Available Engineering Programs: Computer Science & Engineering (CSE), Information Technology (IT), Electronics & Communication Engineering (ECE), Electrical & Electronics Engineering (EX), Electrical Engineering (EE), Mechanical Engineering (ME), Electronics & Instrumentation (EI), Chemical Engineering, Civil Engineering
- General Contact: 0755-6185300 | info@lnct.ac.in
- Admission Helpline: 7440777111 | 0755-6185350 | 0755-6685400 | admission@lnct.ac.in
- Training & Placement Cell: 9826062730 | 0755-6185341 | jobs@lnct.ac.in
- Facilities: Central Library, Digital Library, Advanced Computer & Electronics Labs, Wi-Fi campus, Separate Hostels for Boys & Girls, Mess & Canteen, Sports Facilities, Auditorium, Transportation & Healthcare
"""


# =============================================================================
# FAQ MATCHING — verified SQLite database answers
# =============================================================================
def normalize_text(text):
    if not text:
        return ""
    text = text.lower()
    text = re.sub(r'[^a-z0-9\s]', ' ', text)
    return ' '.join(text.split())


def find_exact_faq_match(user_message):
    """
    Checks if the user's question directly matches an existing verified FAQ in the SQLite database.
    Returns the verified answer string if matched, else None.
    """
    try:
        norm_user = normalize_text(user_message)
        if not norm_user:
            return None

        faqs = get_faqs()
        if not faqs:
            return None

        user_words = set(norm_user.split())

        for faq in faqs:
            faq_id, question, answer = faq[0], faq[1], faq[2]
            norm_q = normalize_text(question)

            # Exact match
            if norm_user == norm_q:
                return answer

            # Full substring match if length is substantial
            if len(norm_q) > 10 and (norm_q in norm_user or norm_user in norm_q):
                return answer

            # High token overlap match for questions
            q_words = set(norm_q.split())
            if q_words and user_words:
                common = user_words & q_words
                if len(common) == len(q_words) or (len(common) / len(q_words) >= 0.85 and len(common) >= 3):
                    return answer

        return None
    except Exception as e:
        print(f"Error checking exact FAQ match: {e}")
        return None


def get_relevant_faq_context(user_message):
    """
    Searches all FAQ entries semantically (keyword overlap) and returns
    the most relevant verified LNCT facts as a context string.
    This context is injected into the LLM prompt.
    """
    try:
        faqs = get_faqs()
        if not faqs:
            return ""

        message_words = set(re.findall(r'[a-z]+', user_message.lower()))
        stop_words = {'what', 'is', 'are', 'the', 'a', 'an', 'in', 'of', 'for',
                      'to', 'how', 'do', 'does', 'can', 'tell', 'me', 'about',
                      'at', 'my', 'i', 'and', 'or', 'this', 'that', 'it', 'its',
                      'please', 'would', 'could', 'should', 'will', 'give', 'get'}
        message_words -= stop_words

        scored = []
        for faq in faqs:
            faq_id, question, answer = faq[0], faq[1], faq[2]
            faq_words = set(re.findall(r'[a-z]+', (question + ' ' + answer).lower()))
            faq_words -= stop_words
            overlap = len(message_words & faq_words)
            if overlap > 0:
                scored.append((overlap, question, answer))

        if not scored:
            return ""

        scored.sort(key=lambda x: x[0], reverse=True)
        top_entries = scored[:3]

        context_parts = []
        for _, question, answer in top_entries:
            context_parts.append(f"Q: {question}\nA: {answer}")

        return "\n\n".join(context_parts)

    except Exception as e:
        print(f"Error building FAQ context: {e}")
        return ""


# =============================================================================
# LLM API DISPATCHER — OpenAI / Gemini with robust error handling
# =============================================================================
def call_llm_api(system_prompt, user_content):
    """
    Dispatches request to configured LLM API (OpenAI or Gemini).
    Handles timeouts, rate limits, authentication errors, and empty responses.
    """
    openai_key = app.config.get('OPENAI_API_KEY')
    gemini_key = app.config.get('GEMINI_API_KEY')

    if not openai_key and not gemini_key:
        raise MissingAPIKeyError("No API key configured for OpenAI or Gemini.")

    errors = []

    # 1. Try OpenAI if configured
    if openai_client:
        try:
            model_name = app.config.get('OPENAI_MODEL', 'gpt-3.5-turbo')
            response = openai_client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user",   "content": user_content}
                ],
                max_tokens=650,
                temperature=0.7,
                timeout=20.0
            )
            if response.choices and response.choices[0].message and response.choices[0].message.content:
                text = response.choices[0].message.content.strip()
                if text:
                    return text
                raise EmptyResponseError("OpenAI returned an empty response.")
            else:
                raise EmptyResponseError("OpenAI returned no choices.")
        except RateLimitError as e:
            errors.append(f"OpenAI Quota/Rate Limit: {e}")
            if not gemini_key:
                raise RateLimitOrQuotaError(str(e))
        except APITimeoutError as e:
            errors.append(f"OpenAI Timeout: {e}")
            if not gemini_key:
                raise TimeoutErrorCustom(str(e))
        except AuthenticationError as e:
            errors.append(f"OpenAI Authentication: {e}")
            if not gemini_key:
                raise AuthenticationErrorCustom(str(e))
        except APIError as e:
            errors.append(f"OpenAI APIError: {e}")
            if not gemini_key:
                raise LLMError(str(e))
        except Exception as e:
            errors.append(f"OpenAI General Error: {e}")
            if not gemini_key:
                raise e

    # 2. Try Gemini if configured (primary or fallback if OpenAI failed)
    if gemini_key:
        candidate_models = [
            app.config.get('GEMINI_MODEL', 'gemini-3.1-flash-lite-preview'),
            'gemini-3-flash-preview',
            'gemini-flash-latest'
        ]
        gemini_errors = []
        payload = {
            "system_instruction": {
                "parts": [{"text": system_prompt}]
            },
            "contents": [
                {"role": "user", "parts": [{"text": user_content}]}
            ],
            "generationConfig": {
                "temperature": 0.7,
                "maxOutputTokens": 800
            }
        }
        for model in candidate_models:
            try:
                gemini_url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={gemini_key}"
                res = requests.post(gemini_url, json=payload, timeout=20.0)
                if res.status_code == 200:
                    data = res.json()
                    candidates = data.get("candidates", [])
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts", [])
                        if parts and "text" in parts[0]:
                            text = parts[0]["text"].strip()
                            if text:
                                return text
                    raise EmptyResponseError("Gemini returned an empty response.")
                elif res.status_code in (429, 403):
                    gemini_errors.append(f"{model} quota/rate limit: {res.text}")
                    continue
                elif res.status_code in (503, 500, 404):
                    gemini_errors.append(f"{model} temporarily unavailable ({res.status_code})")
                    continue
                elif res.status_code == 400:
                    raise AuthenticationErrorCustom(f"Gemini API key or request error (HTTP 400): {res.text}")
                else:
                    gemini_errors.append(f"{model} error {res.status_code}")
            except requests.exceptions.Timeout:
                gemini_errors.append(f"{model} timed out")
                continue
            except (AuthenticationErrorCustom, EmptyResponseError):
                raise
            except Exception as e:
                gemini_errors.append(f"{model} exception: {e}")
                continue

        if gemini_errors:
            if any("quota" in e or "429" in e for e in gemini_errors):
                raise RateLimitOrQuotaError("; ".join(gemini_errors))
            raise LLMError("; ".join(gemini_errors))

    if errors:
        raise LLMError("; ".join(errors))
    raise MissingAPIKeyError("No working LLM API configured.")


# =============================================================================
# SMART COLLEGE AGENT — intent routing and conversation-aware context
# =============================================================================
COLLEGE_INTENT_RULES = {
    'admission': ('admission', 'admit', 'apply', 'application', 'enroll', 'eligibility', 'counselling', 'dte'),
    'branches': ('branch', 'course', 'courses', 'program', 'cse', 'it', 'ece', 'mechanical', 'civil', 'chemical'),
    'fees': ('fee', 'fees', 'cost', 'tuition', 'payment', 'scholarship'),
    'hostel': ('hostel', 'room', 'mess', 'accommodation', 'hostel fee'),
    'placement': ('placement', 'placements', 'recruiter', 'recruitment', 'internship', 'job', 'package'),
    'facility': ('facility', 'facilities', 'library', 'laboratory', 'lab', 'canteen', 'sports', 'campus', 'hostel'),
    'contact': ('contact', 'phone', 'email', 'address', 'location', 'office', 'helpline'),
    'academic': ('syllabus', 'exam', 'exam date', 'timetable', 'study', 'subject', 'java', 'dbms', 'oop', 'python', 'data structure', 'algorithm', 'machine learning'),
}


def classify_college_intent(message):
    """Identify the student's likely college-information intent."""
    normalized = normalize_text(message)
    scores = {intent: 0 for intent in COLLEGE_INTENT_RULES}

    for intent, keywords in COLLEGE_INTENT_RULES.items():
        for keyword in keywords:
            if keyword in normalized:
                scores[intent] += 2 if len(keyword) > 3 else 1

    intent = max(scores, key=scores.get)
    if scores[intent] == 0:
        return 'general'
    return intent


def get_conversation_context(user_id, limit=6):
    """Build short recent chat context for follow-up questions."""
    if not user_id:
        return ""

    try:
        history = get_chat_history(user_id)
        if not history:
            return ""

        recent = history[-limit:]
        parts = []
        for sender, message, _timestamp in recent:
            role = 'Student' if sender == 'user' else 'Assistant'
            parts.append(f"{role}: {message[:500]}")
        return '\n'.join(parts)
    except Exception as exc:
        print(f"Error building conversation context: {exc}")
        return ""


# =============================================================================
# CHATBOT RESPONSE CONTROLLER
# =============================================================================
def get_ai_response(message, user_id=None):
    """
    Main chatbot enquiry handler:
    1. If the question matches or is directly found in the SQLite FAQ database,
       return the verified database answer.
    2. If not found in the FAQ database:
       DO NOT return "Currently unavailable."
       Send to configured LLM API (OpenAI/Gemini) with verified context and
       custom LNCT student helpdesk system prompt.
    3. Handles missing API keys, timeouts, rate limits, empty responses, and API failures.
    """
    if not message or not message.strip():
        return "Please ask a question, and I'll be glad to help!"

    # Step 1: Check existing FAQ database for direct match
    verified_faq_answer = find_exact_faq_match(message)
    if verified_faq_answer:
        return verified_faq_answer

    # Step 2: Route the question through the smart college agent
    intent = classify_college_intent(message)
    relevant_context = get_relevant_faq_context(message)
    conversation_context = get_conversation_context(user_id)

    user_content = f"Detected Student Intent: {intent}\n\n"

    if conversation_context:
        user_content += (
            "Recent Conversation Context:\n"
            "---\n"
            f"{conversation_context}\n"
            "---\n\n"
        )

    if relevant_context:
        user_content += (
            "Verified LNCT Information from College Database:\n"
            "---\n"
            f"{relevant_context}\n"
            "---\n\n"
        )

    user_content += (
        "Answering Strategy:\n"
        "- Use the verified context whenever it is relevant.\n"
        "- If the question is college-specific and verified data is missing, say that clearly and direct the student to the official website or the appropriate college contact.\n"
        "- If it is a general academic or technical question, answer directly and comprehensively.\n"
        "- Use short headings and separate bullets or numbered steps where required.\n\n"
        f"Student Question: {message}"
    )

    # Step 3: Send to LLM API
    try:
        return call_llm_api(LNCT_SYSTEM_PROMPT, user_content)

    except MissingAPIKeyError:
        return (
            "The AI assistant is currently not configured with an API key. "
            "Please configure OPENAI_API_KEY or GEMINI_API_KEY in the .env file.\n\n"
            "For verified LNCT college information, please visit https://lnct.ac.in/ or "
            "contact the admission helpline at 7440777111 / 0755-6185300."
        )

    except RateLimitOrQuotaError:
        return (
            "The AI service rate limit or quota has been reached. "
            "Please check your API account credits or configure a valid GEMINI_API_KEY in the .env file.\n\n"
            "For official LNCT enquiries, visit https://lnct.ac.in/ or contact 7440777111 / 0755-6185300."
        )

    except TimeoutErrorCustom:
        return "The AI service request timed out while generating your response. Please try asking again in a moment."

    except AuthenticationErrorCustom:
        return (
            "The AI service could not be authenticated. Please verify your API key in the .env file. "
            "For official LNCT queries, visit https://lnct.ac.in/."
        )

    except EmptyResponseError:
        return "The AI assistant returned an empty response. Please rephrase your question."

    except Exception as e:
        print(f"Chatbot error: {e}")
        return (
            "The AI service is currently experiencing technical difficulties. "
            "For LNCT Bhopal enquiries, please visit https://lnct.ac.in/ or call 0755-6185300 / 7440777111."
        )



# =============================================================================
# OFFLINE FALLBACK — keyword-based engine when OpenAI is unavailable
# =============================================================================
def contains_keyword(message, keyword):
    keyword = keyword.lower().strip()
    if not keyword:
        return False
    pattern = r'(?<![a-z0-9])' + re.escape(keyword) + r'(?![a-z0-9])'
    return re.search(pattern, message.lower()) is not None


def get_fallback_response(message):
    """
    Keyword-based offline fallback. Only used when OpenAI API is
    unavailable or returns an error. Covers common LNCT topics.
    For general educational questions it returns a helpful prompt
    directing the user to try again when AI is available.
    """
    message_lower = message.lower()

    response_map = {
        'admission': {
            'triggers': ['admission', 'admit', 'apply', 'application', 'enroll', 'enrollment',
                         'counselling', 'counseling', 'dte', 'mp counselling'],
            'response': ("For admissions at LNCT Bhopal, the college follows the Madhya Pradesh "
                         "DTE counselling process. Contact:\n"
                         "📞 Helpline: 7440777111\n"
                         "📞 Direct: 0755-6185350 / 0755-6685400\n"
                         "📧 Email: admission@lnct.ac.in\n"
                         "🌐 Website: https://lnct.ac.in/")
        },
        'branches': {
            'triggers': ['cse', 'computer science', 'information technology', 'it', 'ece', 'ec',
                         'electronics', 'electrical', 'mechanical', 'civil', 'chemical',
                         'instrumentation', 'btech', 'be', 'engineering', 'branches', 'branch'],
            'response': ("LNCT Bhopal offers the following B.Tech programs:\n"
                         "• Computer Science & Engineering (CSE)\n"
                         "• Information Technology (IT)\n"
                         "• Electronics & Communication Engineering (ECE/EC)\n"
                         "• Electrical & Electronics Engineering (EX)\n"
                         "• Electrical Engineering (EE)\n"
                         "• Mechanical Engineering (ME)\n"
                         "• Electronics & Instrumentation (EI)\n"
                         "• Chemical Engineering\n"
                         "• Civil Engineering")
        },
        'fees': {
            'triggers': ['fee', 'fees', 'cost', 'tuition', 'price', 'payment', 'financial',
                         'scholarship', 'scholarships'],
            'response': ("I don't have verified current fee information for LNCT Bhopal. "
                         "Please contact the Admission Cell at 7440777111 or visit "
                         "https://lnct.ac.in/ for the latest fee structure.")
        },
        'contact': {
            'triggers': ['contact', 'email', 'phone', 'address', 'location', 'where',
                         'visit', 'reach', 'reception'],
            'response': ("📍 LNCT Campus, Kalchuri Nagar, P.O. Kolua, Raisen Road, Bhopal, MP - 462022\n"
                         "📞 General: 0755-6185300 | info@lnct.ac.in\n"
                         "📞 Admissions: 7440777111\n"
                         "📞 Placements: 9826062730 / 0755-6185341\n"
                         "🌐 https://lnct.ac.in/")
        },
        'hostel': {
            'triggers': ['hostel', 'room', 'mess', 'hostel fee', 'accommodation'],
            'response': ("LNCT Bhopal provides hostel facilities for both boys and girls. "
                         "For current availability, fees and rules, please contact the "
                         "college administration directly.")
        },
        'placement': {
            'triggers': ['placement', 'placements', 'job', 'career', 'internship',
                         'company', 'recruitment', 'placement cell'],
            'response': ("LNCT has an active Training & Placement Cell.\n"
                         "📞 9826062730 / 0755-6185341\n"
                         "📧 jobs@lnct.ac.in\n"
                         "For current placement stats, contact the T&P Cell directly.")
        },
        'about': {
            'triggers': ['about', 'history', 'establish', 'founded', 'vision',
                         'mission', 'affiliation', 'rgpv', 'university'],
            'response': ("LNCT (Lakshmi Narain College of Technology) was established in 1993-94. "
                         "It is affiliated with Rajiv Gandhi Proudyogiki Vishwavidyalaya (RGPV), Bhopal "
                         "and is located at Kalchuri Nagar, Raisen Road, Bhopal, Madhya Pradesh.")
        },
        'greeting': {
            'triggers': ['hi', 'hello', 'hey', 'greetings', 'good morning', 'good afternoon', 'good evening'],
            'response': ("Hello! 👋 I'm the LNCT Bhopal Smart College Helpdesk Assistant. "
                         "I can help you with LNCT information, academics, technical topics, "
                         "career guidance, and more. What would you like to know?")
        },
        'thanks': {
            'triggers': ['thank', 'thanks', 'appreciate', 'grateful'],
            'response': "You're welcome! 😊 Is there anything else I can help you with?"
        },
        'goodbye': {
            'triggers': ['bye', 'goodbye', 'see you', 'farewell'],
            'response': ("Goodbye! 👋 Best of luck with your studies. "
                         "Feel free to come back anytime. Visit https://lnct.ac.in/ for more info!")
        },
        'facility': {
            'triggers': ['facility', 'facilities', 'library', 'lab', 'laboratory',
                         'canteen', 'wifi', 'sports', 'auditorium', 'transport'],
            'response': ("LNCT Bhopal provides:\n"
                         "• Central Library & Digital Library\n"
                         "• Computer & Electronics Laboratories\n"
                         "• Wi-Fi Campus\n"
                         "• Hostel (Boys & Girls), Mess, Canteen\n"
                         "• Sports facilities & Auditorium\n"
                         "• Transportation & Healthcare")
        },
    }

    for category, data in response_map.items():
        for trigger in data['triggers']:
            if contains_keyword(message_lower, trigger):
                return data['response']

    # For general questions when OpenAI is offline
    return ("I'm currently unable to connect to the AI service. "
            "For LNCT-specific information, please visit https://lnct.ac.in/ or "
            "call 0755-6185300. For general academic/technical questions, "
            "please try again in a moment when the AI service is available.")

@app.route('/')
def index():
    if session.get('is_admin'):
        return redirect(url_for('admin_dashboard'))
    if session.get('user_id') is not None and session['user_id'] >= 0:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if session.get('is_admin'):
        return redirect(url_for('admin_dashboard'))
    if session.get('user_id') is not None and session['user_id'] >= 0:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        if not username or not email or not password:
            return render_template('register.html', error='Please complete all fields.')
        if add_user(username, email, password):
            return redirect(url_for('login'))
        return render_template(
            'register.html',
            error='That username or email is already registered. Please try another.'
        )

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if session.get('is_admin'):
        return redirect(url_for('admin_dashboard'))
    if session.get('user_id') is not None and session['user_id'] >= 0:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        
        user = get_user(username)
        if user and user[3] == password:
            session.clear()
            session['user_id'] = user[0]
            session['username'] = user[1]
            session['is_admin'] = user[4] == 1
            if session['is_admin']:
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('dashboard'))

        return render_template('login.html', error="Invalid username or password.")
    
    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    if session.get('is_admin'):
        return redirect(url_for('admin_dashboard'))
    ensure_guest_session()
    return render_template(
        'dashboard.html',
        username=session['username'],
        is_guest=session['user_id'] < 0,
        chat_scope=session['user_id']
    )


@app.route('/clear_chat_history', methods=['POST'])
def clear_chat_history_route():
    ensure_guest_session()
    clear_chat_history(session['user_id'])
    return jsonify({'status': 'success', 'message': 'All chats cleared successfully.'})


@app.route('/chat')
def chat():
    if session.get('is_admin'):
        return redirect(url_for('admin_dashboard'))
    ensure_guest_session()
    chat_history = get_chat_history(session['user_id'])
    return render_template(
        'chat.html',
        username=session['username'],
        chat_history=chat_history,
        is_guest=session['user_id'] < 0,
        chat_scope=session['user_id']
    )

@app.route('/send_message', methods=['POST'])
def send_message():
    ensure_guest_session()

    payload = request.get_json(silent=True)
    if payload is None:
        return jsonify({
            'status': 'error',
            'code': 'invalid_request',
            'message': 'Invalid request. Please send your question again.'
        }), 400

    user_message = str(payload.get('message', '')).strip()
    if not user_message:
        return jsonify({
            'status': 'error',
            'code': 'empty_query',
            'message': 'Please enter a question before sending.'
        }), 400

    try:
        ai_response = get_ai_response(user_message, session['user_id'])
        media_response = get_campus_media(user_message)

        if media_response:
            if media_response.get('category') == 'instagram':
                ai_response = (
                    "The official LNCT Group Instagram ID is **@lnctgroupofcolleges**. "
                    "You can open the profile for the latest campus photos, events, and announcements."
                )
            else:
                ai_response = (
                    "Here are official LNCT campus views. You can also explore the "
                    "interactive 360-degree virtual tour."
                )

        add_chat_message(session['user_id'], 'user', user_message)
        add_chat_message(session['user_id'], 'ai', ai_response)

        return jsonify({
            'status': 'success',
            'response': ai_response,
            'media': media_response
        })
    except Exception as error:
        print(f"Chat request error: {error}")
        return jsonify({
            'status': 'error',
            'code': 'service_error',
            'message': (
                'The chatbot is temporarily unavailable. '
                'Please check your internet connection and try again.'
            )
        }), 503


@app.route('/upload_document', methods=['POST'])
def upload_document():
    ensure_guest_session()

    uploaded_file = request.files.get('document')
    if not uploaded_file or not uploaded_file.filename:
        return jsonify({
            'status': 'error',
            'code': 'missing_document',
            'message': 'Please select a document to upload.'
        }), 400

    allowed_extension = '.txt'
    if not uploaded_file.filename.lower().endswith(allowed_extension):
        return jsonify({
            'status': 'error',
            'code': 'unsupported_document',
            'message': 'Unsupported document format. Please upload a .txt text file.'
        }), 415

    try:
        content = uploaded_file.read(100001)
        if len(content) > 100000:
            return jsonify({
                'status': 'error',
                'code': 'document_too_large',
                'message': 'The document is too large. Please upload a text file smaller than 100 KB.'
            }), 413

        text = content.decode('utf-8')
        if not text.strip():
            return jsonify({
                'status': 'error',
                'code': 'empty_document',
                'message': 'The uploaded document is empty. Please choose a document containing text.'
            }), 400

        add_chat_message(
            session['user_id'],
            'ai',
            f'Document "{uploaded_file.filename}" was uploaded successfully.'
        )
        return jsonify({
            'status': 'success',
            'filename': uploaded_file.filename,
            'text': text[:10000]
        })
    except UnicodeDecodeError:
        return jsonify({
            'status': 'error',
            'code': 'unsupported_document',
            'message': 'Unsupported document content. Please upload a UTF-8 encoded .txt file.'
        }), 415
    except Exception as error:
        print(f"Document upload error: {error}")
        return jsonify({
            'status': 'error',
            'code': 'service_error',
            'message': 'The document could not be processed. Please try again.'
        }), 503

@app.route('/admin')
def admin_dashboard():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    return render_template('admin.html')

@app.route('/admin/queries')
def admin_queries():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    
    faqs = get_faqs()
    return render_template('admin_queries.html', faqs=faqs)


@app.route('/admin/users')
def admin_users():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))

    users = get_users()
    return render_template('admin_users.html', users=users)


@app.route('/admin/delete_user/<int:user_id>', methods=['POST'])
def delete_user_route(user_id):
    if 'user_id' not in session or not session.get('is_admin'):
        return jsonify({'status': 'error', 'message': 'Unauthorized'})

    if session['user_id'] == user_id:
        return jsonify({'status': 'error', 'message': 'You cannot delete your own admin account.'})

    delete_user(user_id)
    return jsonify({'status': 'success', 'message': 'User deleted successfully.'})


@app.route('/admin/analytics')
def admin_analytics():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))

    stats = get_chat_stats()
    return render_template('admin_analytics.html', stats=stats)


@app.route('/admin/settings')
def admin_settings():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))

    ai_provider = 'OpenAI' if app.config.get('OPENAI_API_KEY') else 'Gemini' if app.config.get('GEMINI_API_KEY') else 'Not configured'
    settings = {
        'app_name': 'LNCT Bhopal Smart College Helpdesk',
        'debug_mode': app.debug,
        'database': app.config.get('DATABASE'),
        'ai_provider': ai_provider,
        'openai_status': 'Configured' if app.config.get('OPENAI_API_KEY') else 'Missing',
        'gemini_status': 'Configured' if app.config.get('GEMINI_API_KEY') else 'Missing',
    }
    return render_template('admin_settings.html', settings=settings)


@app.route('/admin/add_query', methods=['POST'])
def add_query():
    if 'user_id' not in session or not session.get('is_admin'):
        return jsonify({'status': 'error', 'message': 'Unauthorized'})
    
    question = request.json['question']
    answer = request.json['answer']
    
    add_faq(question, answer)
    return jsonify({'status': 'success'})

@app.route('/admin/update_query/<int:faq_id>', methods=['POST'])
def update_query(faq_id):
    if 'user_id' not in session or not session.get('is_admin'):
        return jsonify({'status': 'error', 'message': 'Unauthorized'})
    
    question = request.json['question']
    answer = request.json['answer']
    
    update_faq(faq_id, question, answer)
    return jsonify({'status': 'success'})

@app.route('/admin/delete_query/<int:faq_id>', methods=['POST'])
def delete_query(faq_id):
    if 'user_id' not in session or not session.get('is_admin'):
        return jsonify({'status': 'error', 'message': 'Unauthorized'})
    
    delete_faq(faq_id)
    return jsonify({'status': 'success'})

@app.route('/test_openai')
@app.route('/test_ai')
def test_ai():
    """Test route to check if configured AI API (OpenAI/Gemini) is working"""
    try:
        response_text = call_llm_api(
            system_prompt="You are a helpful assistant.",
            user_content="Say 'AI connection successful' in one short sentence."
        )
        return f"AI API connection successful: {response_text}"
    except Exception as e:
        return f"AI connection error: {str(e)}"

@app.route('/test_fallback')
def test_fallback():
    """Test route to check fallback responses"""
    test_questions = [
        "What branches are available at LNCT Bhopal?",
        "How do I apply for admission to LNCT?",
        "What are the facilities at LNCT Bhopal?",
        "Does LNCT provide hostel facilities?",
        "How can I contact LNCT?",
        "What is the current fee structure at LNCT?"
    ]
    
    results = []
    for question in test_questions:
        response = get_fallback_response(question)
        results.append(f"Q: {question}\nA: {response}\n")
    
    return "<pre>" + "\n".join(results) + "</pre>"

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# =============================================================================
# CAMPUS MEDIA DETECTION
# =============================================================================
CAMPUS_MEDIA = {
    "campus": [
        {"title": "LNCT Campus Facilities", "url": "/static/images/campus-facilities.jpg"},
        {"title": "LNCT Canteen", "url": "/static/images/canteen.jpg"},
        {"title": "LNCT Sports Academy", "url": "/static/images/sports.jpg"},
        {"title": "LNCT Hostel", "url": "/static/images/hostel.jpg"}
    ],
    "library": [
        {"title": "LNCT Digital Library", "url": "/static/images/campus-facilities.jpg"}
    ],
    "canteen": [
        {"title": "LNCT Canteen", "url": "/static/images/canteen.jpg"}
    ],
    "sports": [
        {"title": "LNCT Sports Academy", "url": "/static/images/sports.jpg"}
    ],
    "hostel": [
        {"title": "LNCT Hostel", "url": "/static/images/hostel.jpg"}
    ],
    "transport": [
        {"title": "LNCT Transportation", "url": "/static/images/transport.jpg"}
    ]
}


def get_campus_media(message):
    """Return official LNCT media for campus-photo and social-media enquiries."""
    normalized = normalize_text(message)

    instagram_words = ('instagram', 'insta', 'social media', 'ig id', 'instagram id')
    asks_instagram = any(word in normalized for word in instagram_words)

    photo_words = ('photo', 'photos', 'photograph', 'photographs', 'picture', 'pictures',
                   'pic', 'pics', 'image', 'images', 'snapshot', 'gallery', 'campus view',
                   'campus tour', 'show me')
    asks_photos = any(word in normalized for word in photo_words)

    if asks_instagram:
        items = CAMPUS_MEDIA['campus'] if asks_photos else []
        return {
            'category': 'instagram',
            'items': items,
            'instagram_url': 'https://www.instagram.com/lnctgroupofcolleges/',
            'instagram_id': '@lnctgroupofcolleges',
            'tour_url': None
        }

    campus_words = ('campus', 'lnct', 'facility', 'facilities', 'infrastructure')

    requests_media = asks_photos
    requests_vision = 'virtual tour' in normalized or 'campus tour' in normalized

    if not (requests_media or requests_vision or
            (('show' in normalized or 'see' in normalized) and
             any(word in normalized for word in campus_words))):
        return None

    if 'library' in normalized:
        category = 'library'
    elif 'canteen' in normalized:
        category = 'canteen'
    elif 'sports' in normalized or 'ground' in normalized:
        category = 'sports'
    elif 'hostel' in normalized:
        category = 'hostel'
    elif 'transport' in normalized or 'bus' in normalized:
        category = 'transport'
    else:
        category = 'campus'

    return {
        'category': category,
        'items': CAMPUS_MEDIA[category],
        'tour_url': 'https://tour.lnct.ac.in/LNCT/'
    }

@app.route('/media')
def media():
    if session.get('is_admin'):
        return redirect(url_for('admin_dashboard'))
    ensure_guest_session()
    return render_template('media.html', username=session['username'])

if __name__ == '__main__':
    if app.config.get('OPENAI_API_KEY'):
        print("OpenAI API key configured. AI integration enabled.")
    elif app.config.get('GEMINI_API_KEY'):
        print("Gemini API key configured. AI integration enabled.")
    else:
        print("No AI API key found. Using database responses only.")
    
    app.run(debug=True)
