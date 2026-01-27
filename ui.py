import streamlit as st
from datetime import datetime
import tempfile

from app import (
    run_multi_agent_workflow,
    WorkflowInput,
    research_chatbot,
    generate_pdf_report,
    generate_ppt,
    search_faiss,
)

st.set_page_config(page_title="AI Research Platform", page_icon="🤖", layout="wide")

if "history" not in st.session_state:
    st.session_state.history = []
if "chat" not in st.session_state:
    st.session_state.chat = []
if "result" not in st.session_state:
    st.session_state.result = None

# <<<<<<<<<<<<<<<<<<<<<<<Sidebar ----------------
st.sidebar.title("⚙ Controls")
st.sidebar.subheader("Offline Search")

offline_q = st.sidebar.text_input("Search previous research")
if st.sidebar.button("Search Offline") and offline_q:
    results = search_faiss(offline_q)
    for r in results:
        st.sidebar.write(r[:200] + "...")

st.sidebar.markdown("---")
st.sidebar.subheader("History")
for h in st.session_state.history[::-1]:
    st.sidebar.write("•", h)


st.title("🤖 Multi-Agent Research System")
st.caption("Research assistant with extra productivity tools(Wikipedia + Arxiv)")

query = st.text_input("Research Topic", placeholder="Artificial Intelligence in Healthcare")
start = st.button("🚀 Start Research")

if start and query.strip():
    with st.status("Research workflow running...", expanded=True) as status:
        status.update(label="Collecting data...")
        st.session_state.result = run_multi_agent_workflow(WorkflowInput(query=query))
        status.update(label="AI analysis complete", state="complete")

    st.session_state.history.append(query)
    st.session_state.chat = []

result = st.session_state.result

# <<<<<<<<<<<<<<<<<<<<<<Display Result ----------------
if result:
    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
        "🔎 Research",
        "📑 Analysis",
        "📊 Reliability",
        "💬 Chatbot",
        "✉ Email",
        "⬇ Reports"
    ])

    with tab1:
        st.expander("Web Data").write(result["web_data"])
        st.expander("Wikipedia").write(result["wikipedia_data"])
        st.expander("Arxiv").write(result["arxiv_data"])
        st.subheader("Critic Review")
        st.json(result["critic"])

    with tab2:
        s = result["summary"]
        for k, icon in [
            ("topic_overview", ""),
            ("detailed_explanation", ""),
            ("advantages", "✅"),
            ("disadvantages", "❌"),
            ("key_features", "⭐"),
            ("use_cases", "📌"),
            ("future_scope", ""),
            ("action_items", "➡"),
        ]:
            if k in s:
                st.subheader(k.replace("_", " ").title())
                if isinstance(s[k], list):
                    for v in s[k]:
                        st.write(icon + " " + v)
                else:
                    st.write(s[k])

    with tab3:
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Web", f"{result['reliability']['web']}%")
        col2.metric("Wikipedia", f"{result['reliability']['wikipedia']}%")
        col3.metric("Arxiv", f"{result['reliability']['arxiv']}%")
        col4.metric("Overall", f"{result['reliability']['overall']}%")

    with tab4:
        user_q = st.text_input("Ask about this research")
        if st.button("Ask") and user_q:
            ans = research_chatbot(result["research_text"], user_q)
            st.session_state.chat.append((user_q, ans))

        for q, a in st.session_state.chat[::-1]:
            st.markdown(f"**You:** {q}")
            st.markdown(f"**AI:** {a}")

    with tab5:
        st.subheader("Generated Professional Email")
        st.text_area("", result["email"], height=250)

        st.download_button(
            "⬇ Download Email (TXT)",
            data=result["email"],
            file_name="generated_email.txt",
            mime="text/plain",
        )

    with tab6:
        col1, col2 = st.columns(2)

        with col1:
            if st.button("📄 Generate PDF"):
                with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                    generate_pdf_report(tmp.name, query, result["summary"])
                    st.download_button("Download PDF", open(tmp.name, "rb"), file_name="research_report.pdf")

        with col2:
            if st.button("📊 Generate PPT"):
                with tempfile.NamedTemporaryFile(delete=False, suffix=".pptx") as tmp:
                    generate_ppt(tmp.name, query, result["summary"])
                    st.download_button("Download PPT", open(tmp.name, "rb"), file_name="research_presentation.pptx")

    st.success(f"Generated on {datetime.now().strftime('%d %b %Y %H:%M')}")

st.caption("Developed by Abhishek Shrotriya | Infosys Springboard Internship – Batch 8 | Mentor: Simran Ma’am | Coordinator: Heema Ma’am")
