import json
import re
import streamlit as st
import streamlit.components.v1 as components
from google import genai
from pypdf import PdfReader
from youtube_transcript_api import YouTubeTranscriptApi

st.set_page_config(
    page_title="StudyForge AI — Smart Quiz Generator",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- MODERN SAAS CSS ---
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}

/* Hide default Streamlit top bar & footer */
header[data-testid="stHeader"] {background: transparent;}
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}

/* Clean dark mesh canvas */
.stApp {
    background-color: #090D16;
    background-image: 
        radial-gradient(at 0% 0%, rgba(79, 70, 229, 0.18) 0px, transparent 50%),
        radial-gradient(at 100% 0%, rgba(14, 165, 233, 0.14) 0px, transparent 50%);
    color: #F1F5F9;
}

/* Sidebar styling */
section[data-testid="stSidebar"] {
    background-color: #0D1322;
    border-right: 1px solid #1E293B;
}

/* Top Navbar */
.navbar {
    margin-top: 1.5rem;
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 14px 24px;
    background: rgba(15, 23, 42, 0.8);
    border: 1px solid #1E293B;
    border-radius: 14px;
    margin-bottom: 24px;
    backdrop-filter: blur(10px);
}
.brand {
    font-size: 1.35rem;
    font-weight: 800;
    background: linear-gradient(90deg, #818CF8, #38BDF8);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}
.badge {
    background: rgba(99, 102, 241, 0.15);
    color: #A5B4FC;
    border: 1px solid rgba(99, 102, 241, 0.35);
    padding: 4px 12px;
    border-radius: 999px;
    font-size: 0.8rem;
    font-weight: 600;
}

/* Card containers */
div[data-testid="stVerticalBlockBorderWrapper"] {
    background: #0F172A;
    border: 1px solid #1E293B !important;
    border-radius: 16px !important;
    padding: 16px !important;
    box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.4);
}

/* Primary CTA Button */
button[kind="primary"] {
    background: linear-gradient(135deg, #4F46E5 0%, #7C3AED 100%) !important;
    color: white !important;
    border: none !important;
    border-radius: 10px !important;
    padding: 0.6rem 1.2rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.3px;
    box-shadow: 0 4px 14px rgba(79, 70, 229, 0.45) !important;
}
button[kind="primary"]:hover {
    opacity: 0.92;
}
</style>
""", unsafe_allow_html=True)

# --- HELPER FUNCTIONS ---
def play_sound(is_correct):
    freq1, freq2 = (660, 880) if is_correct else (220, 165)
    components.html(f"""
        <script>
        const ctx = new (window.AudioContext || window.webkitAudioContext)();
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = "{ 'sine' if is_correct else 'sawtooth' }";
        osc.frequency.setValueAtTime({freq1}, ctx.currentTime);
        osc.frequency.setValueAtTime({freq2}, ctx.currentTime + 0.14);
        gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.38);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start();
        osc.stop(ctx.currentTime + 0.38);
        </script>
    """, height=0)

def extract_pdf_text(uploaded_pdf):
    reader = PdfReader(uploaded_pdf)
    return "\n".join(page.extract_text() or "" for page in reader.pages)

def extract_youtube_text(url):
    match = re.search(r"(?:v=|youtu\.be/|shorts/)([a-zA-Z0-9_-]{11})", url)
    if not match:
        raise ValueError("Invalid YouTube link. Please paste a valid video URL.")
    transcript = YouTubeTranscriptApi().fetch(match.group(1))
    return " ".join(snippet.text for snippet in transcript)

# --- SIDEBAR ---
with st.sidebar:
    api_key = st.secrets.get("GEMINI_API_KEY", "")
    st.markdown("### 🎛️ Quiz Parameters")
    num_questions = st.slider("Questions", 1, 10, 4)
    difficulty = st.select_slider("Difficulty", options=["Easy", "Medium", "Hard"], value="Medium")
    st.divider()
    st.markdown("**Supported Formats:**\n- 📄 PDF & TXT Documents\n- 🎥 YouTube Video Lectures\n- 📝 Raw Study Notes")

# --- TOP NAVBAR ---
st.markdown("""
<div class="navbar">
    <div class="brand">⚡ StudyForge AI</div>
    <div class="badge">Powered by Gemini Flash-Lite</div>
</div>
""", unsafe_allow_html=True)

# --- TWO-COLUMN WORKSPACE ---
left_col, right_col = st.columns([1.05, 1.25], gap="large")

with left_col:
    st.markdown("#### 1. Add Study Source")
    with st.container(border=True):
        tab_pdf, tab_yt, tab_txt = st.tabs(["📄 PDF / TXT", "🎥 YouTube", "📝 Paste Text"])
        notes_text = ""

        with tab_pdf:
            uploaded_file = st.file_uploader("Upload notes", type=["pdf", "txt"], label_visibility="collapsed")
            if uploaded_file:
                try:
                    notes_text = extract_pdf_text(uploaded_file) if uploaded_file.name.endswith(".pdf") else uploaded_file.read().decode("utf-8")
                    st.success(f"Ready: **{uploaded_file.name}** ({len(notes_text):,} chars)")
                except Exception as e:
                    st.error(f"File error: {e}")

        with tab_yt:
            yt_url = st.text_input("YouTube URL", placeholder="https://www.youtube.com/watch?v=...")
            if yt_url.strip():
                try:
                    with st.spinner("Extracting video captions..."):
                        notes_text = extract_youtube_text(yt_url.strip())
                    st.success(f"Captions loaded ({len(notes_text):,} chars)")
                except Exception as e:
                    st.error(f"YouTube error: {e}")

        with tab_txt:
            pasted = st.text_area("Paste notes", height=160, placeholder="Paste lecture notes, textbook paragraphs, or formulas...", label_visibility="collapsed")
            if pasted.strip():
                notes_text = pasted

        generate_btn = st.button("✨ Generate Interactive Quiz", type="primary", use_container_width=True)

    if generate_btn:
        if not api_key:
            st.error("API key not configured in Streamlit Secrets.")
        elif not notes_text.strip():
            st.warning("Upload a PDF, paste a YouTube link, or enter notes first.")
        else:
            try:
                with st.spinner("Building your custom quiz..."):
                    client = genai.Client(api_key=api_key)
                    prompt = f"""
                    Create {num_questions} {difficulty}-level multiple-choice questions from this study material.
                    Return ONLY valid JSON (no markdown backticks) in this exact schema:
                    [
                      {{
                        "question": "Question text?",
                        "options": ["A. Option 1", "B. Option 2", "C. Option 3", "D. Option 4"],
                        "answer": "A",
                        "explanation": "1-sentence explanation of why this is right."
                      }}
                    ]
                    Material:
                    {notes_text[:25000]}
                    """
                    res = None
                    for model_name in ["gemini-3.5-flash-lite", "gemini-2.5-flash-lite", "gemini-2.5-flash"]:
                        try:
                            res = client.models.generate_content(model=model_name, contents=prompt)
                            break
                        except Exception as model_err:
                            if "503" in str(model_err) and model_name != "gemini-2.5-flash":
                                continue
                            raise model_err
                    clean_json = res.text.strip().removeprefix("```json").removesuffix("```").strip()
                    st.session_state["questions"] = json.loads(clean_json)
            except Exception as e:
                st.error(f"Generation failed: {e}")

with right_col:
    st.markdown("#### 2. Interactive Practice Quiz")
    if "questions" not in st.session_state:
        with st.container(border=True):
            st.info("👈 Upload a PDF, paste a YouTube link, or add notes on the left and click **Generate Interactive Quiz** to start.")
    else:
        user_answers = {}
        for i, q in enumerate(st.session_state["questions"]):
            with st.container(border=True):
                st.caption(f"QUESTION {i+1} / {len(st.session_state['questions'])} • {difficulty.upper()}")
                st.markdown(f"**{q['question']}**")
                user_answers[i] = st.radio("Choice", q["options"], key=f"q_{i}", index=None, label_visibility="collapsed")

        if st.button("✅ Submit & Grade Answers", type="primary", use_container_width=True):
            score = 0
            total = len(st.session_state["questions"])
            for i, q in enumerate(st.session_state["questions"]):
                chosen = user_answers[i]
                exp = q.get("explanation", "")
                if chosen and chosen.startswith(q["answer"]):
                    score += 1
                    st.success(f"**Q{i+1}: Correct!** {exp}")
                else:
                    st.error(f"**Q{i+1}: Incorrect** (Answer: {q['answer']}) — {exp}")

            pct = int((score / total) * 100)
            with st.container(border=True):
                m1, m2, m3 = st.columns(3)
                m1.metric("Score", f"{score}/{total}")
                m2.metric("Accuracy", f"{pct}%")
                m3.metric("Status", "Passed 🎉" if score >= total / 2 else "Review 📚")

            passed = score >= (total / 2)
            play_sound(passed)
            if passed:
                st.balloons()
