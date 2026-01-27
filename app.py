import os
import json
from typing import Dict, Any, List
from dotenv import load_dotenv
from pydantic import BaseModel
from ddgs import DDGS
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_community.tools import WikipediaQueryRun, ArxivQueryRun
from langchain_community.utilities import WikipediaAPIWrapper, ArxivAPIWrapper

from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from pptx import Presentation

import faiss
import numpy as np

#<<<<<<<<<<<<<<<<<<< ENV >>>>>>>>>>>>>>>>>>>>>
load_dotenv()
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
if not GOOGLE_API_KEY:
    raise ValueError("GOOGLE_API_KEY missing in .env")

llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash-lite",
    google_api_key=GOOGLE_API_KEY,
    temperature=0.3
)

class WorkflowInput(BaseModel):
    query: str

# <<<<<<<<<<<<<<<<<<<<< Utils>>>>>>>>>>>>>>>>>>>
def trim_text(text: str, max_chars: int = 2500):
    return text[:max_chars]

def clean_query_for_wiki(query: str) -> str:
    bad = ["what is", "define", "explain", "about", "?", "."]
    q = query.lower()
    for w in bad:
        q = q.replace(w, "")
    return q.strip().title()

# <<<<<<<<<<<<<<<<<<<<<<Web Search >>>>>>>>>>>>>>>>>>>>>>>>>>
def web_search(query: str) -> str:
    bodies = []
    with DDGS() as ddgs:
        results = ddgs.text(query, max_results=3)
        for r in results:
            if "body" in r:
                bodies.append(r["body"])
    return "\n".join(bodies) if bodies else "No web data found."

# <<<<<<<<<<<<<<<<<<Tools>>>>>>>>>>>>>>>>>>>>>>
wiki_tool = WikipediaQueryRun(api_wrapper=WikipediaAPIWrapper(top_k_results=1, doc_content_chars_max=1500))
arxiv_tool = ArxivQueryRun(api_wrapper=ArxivAPIWrapper(top_k_results=2, doc_content_chars_max=2000))

# <<<<<<<<<<<<<<<<<Reliability Score>>>>>>>>>>>>>>>>>>>>>>>>..
def reliability_score(web: str, wiki: str, arxiv: str) -> Dict[str, int]:
    def score(text, base):
        l = len(text)
        return min(100, base + l // 120)

    web_s = score(web, 50)
    wiki_s = score(wiki, 75)
    arxiv_s = score(arxiv, 85)
    overall = int((web_s + wiki_s + arxiv_s) / 3)

    return {
        "web": web_s,
        "wikipedia": wiki_s,
        "arxiv": arxiv_s,
        "overall": overall
    }

# <<<<<<<<<<<<<<<<<<<< Critic Agent >>>>>>>>>>>>>>>>>>>>>
CRITIC_PROMPT = """
You are a Quality Assurance Analyst. Review this research:
{research_data}

Is it detailed, includes sources, and covers {query}?
Respond in JSON:
{{
  "is_sufficient": true/false,
  "feedback": "Reason for rejection or suggestions"
}}
"""


# <<<<<<<<<<<<<<<<<<<<Chatbot >>>>>>>>>>>>>>>>
def research_chatbot(research_data: str, question: str) -> str:
    prompt = f"""
You are an AI assistant. Answer strictly using the research below.

Research:
{research_data}

User Question: {question}
"""
    return llm.invoke(prompt).content

#<<<<<<<<<<<<<<<<<< PDF Generator ----------------
def generate_pdf_report(filename: str, title: str, summary: Dict[str, Any]):
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(filename, pagesize=A4)
    story = []

    story.append(Paragraph(title, styles['Title']))
    story.append(Spacer(1, 12))

    for key, value in summary.items():
        story.append(Paragraph(f"<b>{key.replace('_',' ').title()}</b>", styles['Heading2']))
        if isinstance(value, list):
            for v in value:
                story.append(Paragraph(f"- {v}", styles['BodyText']))
        else:
            story.append(Paragraph(str(value), styles['BodyText']))
        story.append(Spacer(1, 8))

    doc.build(story)

# <<<<<<<<<<<<<<<<<<<<<<< PPT Generator ----------------
def generate_ppt(filename: str, topic: str, summary: Dict[str, Any]):
    prs = Presentation()

    def add_slide(title, content):
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = title
        slide.placeholders[1].text = content

    title_slide = prs.slides.add_slide(prs.slide_layouts[0])
    title_slide.shapes.title.text = topic
    title_slide.placeholders[1].text = "AI Generated Research Presentation"

    for key in ["topic_overview", "detailed_explanation", "future_scope"]:
        if key in summary:
            add_slide(key.replace("_", " ").title(), summary[key])

    for key in ["advantages", "disadvantages", "key_features", "use_cases"]:
        if key in summary:
            add_slide(key.replace("_", " ").title(), "\n".join(summary[key]))

    prs.save(filename)

# <<<<<<<<<<<<<<<<<<<<<<FAISS Offline Store ----------------
FAISS_DIM = 384
index = faiss.IndexFlatL2(FAISS_DIM)
faiss_text_store: List[str] = []

def fake_embedding(text: str) -> np.ndarray:
    np.random.seed(abs(hash(text)) % (10**8))
    return np.random.rand(FAISS_DIM).astype('float32')

def save_to_faiss(text: str):
    emb = fake_embedding(text)
    index.add(np.array([emb]))
    faiss_text_store.append(text)

def search_faiss(query: str, k: int = 3) -> List[str]:
    if index.ntotal == 0:
        return []
    emb = fake_embedding(query)
    _, I = index.search(np.array([emb]), k)
    return [faiss_text_store[i] for i in I[0] if i < len(faiss_text_store)]

# <<<<<<<<<<<<<<<<<<Main Workflow ----------------
def run_multi_agent_workflow(workflow_input: WorkflowInput) -> Dict[str, Any]:
    query = workflow_input.query

    web_data = web_search(query)

    try:
        wikipedia_data = wiki_tool.run(clean_query_for_wiki(query))
    except:
        wikipedia_data = "No Wikipedia data found."

    try:
        arxiv_data = arxiv_tool.run(query)
    except:
        arxiv_data = "No Arxiv data found."

    research = f"""
WEB DATA:
{trim_text(web_data)}

WIKIPEDIA DATA:
{trim_text(wikipedia_data)}

ARXIV DATA:
{trim_text(arxiv_data)}
"""

    critic_prompt = CRITIC_PROMPT.format(research_data=research, query=query)
    critic_raw = llm.invoke(critic_prompt).content

    try:
        critic_json = json.loads(critic_raw)
    except:
        critic_json = {"is_sufficient": True, "feedback": ""}

    summary_prompt = f"""
Return JSON:
{{
  "topic_overview": "...",
  "detailed_explanation": "...",
  "advantages": ["..."],
  "disadvantages": ["..."],
  "key_features": ["..."],
  "use_cases": ["..."],
  "future_scope": "...",
  "action_items": ["..."]
}}

Research:
{research}
"""

    summary_raw = llm.invoke(summary_prompt).content
    try:
        summary_json = json.loads(summary_raw)
    except:
        summary_json = {"topic_overview": summary_raw}

    email_prompt = f"Write a short professional business email based on this summary:\n{summary_json.get('topic_overview','')}"
    email_text = llm.invoke(email_prompt).content

    scores = reliability_score(web_data, wikipedia_data, arxiv_data)

    save_to_faiss(research)

    return {
        "web_data": web_data,
        "wikipedia_data": wikipedia_data,
        "arxiv_data": arxiv_data,
        "research_text": research,
        "critic": critic_json,
        "reliability": scores,
        "summary": summary_json,
        "email": email_text
    }
