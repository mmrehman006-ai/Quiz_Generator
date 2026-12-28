import json
import os
import re
import streamlit as st
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

st.set_page_config(page_title="AI Quiz Generator App", page_icon="🧠", layout="centered")
st.title("AI Quiz Generator App")
st.caption("Powered by Groq API (free-tier model with JSON quiz grading)")

# Sidebar configuration
with st.sidebar:
    st.header("Settings")
    api_key = os.getenv("GROQ_API_KEY") or st.text_input(
        "Groq API Key",
        type="password",
        help="Get a free key from console.groq.com",
    )
    model = st.selectbox(
        "Model",
        options=["llama-3.3-70b-versatile", "openai/gpt-oss-20b"],
        index=0,
    )
    num_questions = st.slider("Number of Questions", min_value=2, max_value=10, value=5)
    difficulty = st.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1)


def extract_json(text: str) -> dict:
    """Safely parse JSON even if the model wraps it in markdown fences."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.MULTILINE)
    return json.loads(cleaned)


def generate_quiz(client: Groq, model_name: str, topic: str, count: int, level: str) -> list[dict]:
    prompt = f"""
Create a {count}-question multiple-choice quiz about "{topic}" at the "{level}" difficulty level.
Return ONLY valid JSON matching this exact structure:
{{
  "questions": [
    {{
      "question": "Question text",
      "options": ["Option A", "Option B", "Option C", "Option D"],
      "answer": "Exact matching string from options",
      "explanation": "Brief 1-2 sentence explanation"
    }}
  ]
}}
"""
    completion = client.chat.completions.create(
        model=model_name,
        temperature=0.4,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": "You are a precise quiz generator that outputs strict JSON."},
            {"role": "user", "content": prompt},
        ],
    )
    raw = completion.choices[0].message.content or "{}"
    data = extract_json(raw)
    questions = data.get("questions", [])
    if not isinstance(questions, list) or not questions:
        raise ValueError("Model did not return a valid questions list.")
    return questions


topic = st.text_input("Enter a quiz topic", placeholder="e.g., Python decorators, World War II, Photosynthesis")

if st.button("Generate Quiz", type="primary"):
    if not api_key:
        st.error("Please set GROQ_API_KEY in a .env file or paste it in the sidebar.")
    elif not topic.strip():
        st.warning("Please enter a topic first.")
    else:
        with st.spinner("Generating your quiz..."):
            try:
                client = Groq(api_key=api_key)
                st.session_state.quiz = generate_quiz(
                    client=client,
                    model_name=model,
                    topic=topic.strip(),
                    count=num_questions,
                    level=difficulty,
                )
                st.session_state.submitted = False
            except Exception as exc:
                st.error(f"Failed to generate quiz: {exc}")

# Render interactive quiz
if "quiz" in st.session_state and st.session_state.quiz:
    quiz = st.session_state.quiz
    user_answers = {}

    with st.form("quiz_form"):
        for idx, item in enumerate(quiz):
            st.subheader(f"Q{idx + 1}. {item['question']}")
            user_answers[idx] = st.radio(
                "Choose one:",
                options=item["options"],
                key=f"q_{idx}",
                index=None,
            )
        submitted = st.form_submit_button("Submit Quiz")

    if submitted:
        st.session_state.submitted = True
        st.session_state.user_answers = user_answers

    if st.session_state.get("submitted"):
        answers = st.session_state.get("user_answers", {})
        score = sum(
            1 for idx, item in enumerate(quiz) if answers.get(idx) == item.get("answer")
        )
        st.success(f"Your Score: {score} / {len(quiz)}")

        for idx, item in enumerate(quiz):
            chosen = answers.get(idx)
            correct = item.get("answer")
            is_correct = chosen == correct
            status = "✅ Correct" if is_correct else "❌ Incorrect"
            with st.expander(f"Q{idx + 1} — {status}", expanded=not is_correct):
                st.write(f"**Your answer:** {chosen or 'No answer selected'}")
                st.write(f"**Correct answer:** {correct}")
                st.write(f"**Explanation:** {item.get('explanation', '')}")
