# Create a fully integrated multi-model agentic payroll chatbot project with dataset generation and streaming.
# This will write multiple files to /mnt/data/payroll_agent_project, zip them, and make them available for download.

import os, textwrap, json, zipfile, io

root = "/mnt/data/payroll_agent_project"
os.makedirs(root, exist_ok=True)
os.makedirs(os.path.join(root, "data"), exist_ok=True)

# ---------------------- requirements.txt ----------------------
requirements = """\
streamlit==1.36.0
openai==1.42.0
python-dotenv==1.0.1
pandas==2.2.2
numpy==1.26.4
faker==25.2.0
requests==2.32.3
"""
open(os.path.join(root, "requirements.txt"), "w").write(requirements)

# ---------------------- .env.example ----------------------
env_example = """\
# Copy this file to .env and fill in your keys.
TOGETHER_API_KEY=your_together_api_key_here
# Optional: If you want web search via Tavily (https://tavily.com/)
TAVILY_API_KEY=your_tavily_api_key_here
"""
open(os.path.join(root, ".env.example"), "w").write(env_example)

# ---------------------- model_router.py ----------------------
model_router = """\
import os
from openai import OpenAI

# Initialize Together-compatible OpenAI client
def together_client():
    api_key = os.getenv("TOGETHER_API_KEY")
    if not api_key:
        raise RuntimeError("TOGETHER_API_KEY is not set. Put it in your environment or .env file.")
    return OpenAI(api_key=api_key, base_url="https://api.together.xyz/v1")

# Your 4-model approach (exact IDs you requested)
AVAILABLE_MODELS = {
    "deepseek": "deepseek-ai/DeepSeek-R1-Distill-Llama-70B-free",
    "exaone-deep": "lgai/exaone-deep-32b",
    "exaone-instruct": "lgai/exaone-3-5-32b-instruct",
    "llama": "meta-llama/Llama-3.3-70B-Instruct-Turbo-Free",
}

def choose_model(preference: str) -> str:
    \"\"\"Manual selection (if/else).\"\"\"
    return AVAILABLE_MODELS.get(preference, AVAILABLE_MODELS["llama"])

def get_agentic_model(user_prompt: str) -> str:
    \"\"\"Heuristic auto-selection based on query content.\"\"\"
    t = (user_prompt or "").lower()
    if any(k in t for k in ["math", "reason", "logic", "step-by-step", "chain of thought"]):
        return AVAILABLE_MODELS["deepseek"]
    if any(k in t for k in ["research", "summarize", "compare", "overview"]):
        return AVAILABLE_MODELS["exaone-deep"]
    if any(k in t for k in ["instruction", "guide", "how do i", "steps"]):
        return AVAILABLE_MODELS["exaone-instruct"]
    return AVAILABLE_MODELS["llama"]

def pick_model(user_prompt: str, manual_choice: str | None, agentic: bool) -> str:
    if agentic or not manual_choice:
        return get_agentic_model(user_prompt)
    return choose_model(manual_choice)
"""
open(os.path.join(root, "model_router.py"), "w").write(model_router)

# ---------------------- payroll_tools.py ----------------------
payroll_tools = """\
import os
import pandas as pd
from datetime import datetime, timedelta, date

DATA_PATH = os.path.join(os.path.dirname(__file__), "data", "employee_data_5000.csv")

def _read_chunks(chunksize=500):
    return pd.read_csv(DATA_PATH, chunksize=chunksize)

def get_employee_by_id(emp_id: int, chunksize=500):
    for chunk in _read_chunks(chunksize):
        hit = chunk[chunk["id"] == emp_id]
        if not hit.empty:
            return hit.iloc[0].to_dict()
    return None

def get_employee_by_email(email: str, chunksize=500):
    email = (email or "").strip().lower()
    for chunk in _read_chunks(chunksize):
        hit = chunk[chunk["email"].str.lower() == email]
        if not hit.empty:
            return hit.iloc[0].to_dict()
    return None

def _load_all():
    # For updates we load once (5k rows is safe); reads are chunked
    return pd.read_csv(DATA_PATH)

def _save_all(df: pd.DataFrame):
    df.to_csv(DATA_PATH, index=False)

def salary_breakdown(emp: dict) -> dict:
    gross = float(emp.get("gross_salary", 0))
    tax = float(emp.get("tax", 0))
    pension = float(emp.get("pension", 0))
    health = float(emp.get("health_insurance", 0))
    other = float(emp.get("deductions_other", 0))
    overtime = float(emp.get("overtime_hours", 0)) * float(emp.get("overtime_rate", 0))
    bonus = float(emp.get("bonus", 0))
    net = gross - (tax + pension + health + other) + overtime + bonus
    return {
        "gross": round(gross, 2),
        "tax": round(tax, 2),
        "pension": round(pension, 2),
        "health": round(health, 2),
        "other_deductions": round(other, 2),
        "overtime_pay": round(overtime, 2),
        "bonus": round(bonus, 2),
        "net": round(net, 2),
    }

def format_payslip(emp: dict) -> str:
    b = salary_breakdown(emp)
    return (
        f"Payslip for {emp.get('name')} (ID: {emp.get('id')})\\n"
        f"Department: {emp.get('department')} | Role: {emp.get('job_title')}\\n"
        f"Pay Period: {emp.get('pay_period')} | Cycle Day: {emp.get('pay_cycle_day')}\\n"
        f"-------------------------------------------\\n"
        f"Gross Salary: ₦{b['gross']:,}\\n"
        f"  Tax: ₦{b['tax']:,} | Pension: ₦{b['pension']:,} | Health: ₦{b['health']:,}\\n"
        f"  Other Deductions: ₦{b['other_deductions']:,}\\n"
        f"  Overtime Pay: ₦{b['overtime_pay']:,} | Bonus: ₦{b['bonus']:,}\\n"
        f"Net Pay: ₦{b['net']:,}\\n"
        f"Leave Days Remaining: {emp.get('leave_days')}\\n"
        f"Bank: {emp.get('bank_name')} | Acct: ****{str(emp.get('bank_account'))[-4:]}\\n"
    )

def next_pay_date(emp: dict) -> str:
    # Simplified: next occurrence of pay_cycle_day in current/next month
    today = date.today()
    day = int(emp.get("pay_cycle_day", 25))
    # Try this month
    try_date = date(today.year, today.month, min(day, 28 if today.month==2 else 30 if today.month in [4,6,9,11] else 31))
    if try_date >= today:
        return try_date.isoformat()
    # Otherwise next month
    year = today.year + (1 if today.month == 12 else 0)
    month = 1 if today.month == 12 else today.month + 1
    try_date2 = date(year, month, min(day, 28 if month==2 else 30 if month in [4,6,9,11] else 31))
    return try_date2.isoformat()

def update_bank_info(emp_id: int, bank_name: str | None = None, bank_account: str | None = None) -> str:
    df = _load_all()
    mask = df["id"] == emp_id
    if not mask.any():
        return "Employee not found."
    if bank_name:
        df.loc[mask, "bank_name"] = bank_name
    if bank_account:
        df.loc[mask, "bank_account"] = bank_account
    _save_all(df)
    return "Bank information updated."

def update_tax_id(emp_id: int, tax_id: str) -> str:
    df = _load_all()
    mask = df["id"] == emp_id
    if not mask.any():
        return "Employee not found."
    df.loc[mask, "tax_id"] = tax_id
    _save_all(df)
    return "Tax ID updated."

def adjust_leave_days(emp_id: int, delta_days: int) -> str:
    df = _load_all()
    mask = df["id"] == emp_id
    if not mask.any():
        return "Employee not found."
    new_val = max(0, int(df.loc[mask, "leave_days"].iloc[0]) + int(delta_days))
    df.loc[mask, "leave_days"] = new_val
    _save_all(df)
    return f"Leave days updated to {new_val}."

def overtime_summary(emp: dict) -> str:
    return f"Overtime hours: {emp.get('overtime_hours')} at ₦{emp.get('overtime_rate')}/hr"

def bonus_summary(emp: dict) -> str:
    return f"Latest bonus: ₦{emp.get('bonus')}"

def anomaly_checks(emp: dict) -> list[str]:
    issues = []
    b = salary_breakdown(emp)
    if b["net"] < 0:
        issues.append("Net pay is negative; check deductions/inputs.")
    if float(emp.get("overtime_hours", 0)) > 80:
        issues.append("Overtime hours unusually high (> 80).")
    if not str(emp.get("bank_account", "")).strip():
        issues.append("Missing bank account number.")
    return issues
"""
open(os.path.join(root, "payroll_tools.py"), "w").write(payroll_tools)

# ---------------------- web_tools.py ----------------------
web_tools = """\
import os, requests

# Simple Tavily integration (optional). Sign up to get an API key.
# Docs: https://docs.tavily.com/
def web_search(query: str, max_results: int = 5) -> str:
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        return "Web search is disabled (no TAVILY_API_KEY set)."

    url = "https://api.tavily.com/search"
    payload = {
        "api_key": api_key,
        "query": query,
        "include_answer": True,
        "max_results": max_results,
        "search_depth": "basic",
    }
    try:
        resp = requests.post(url, json=payload, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        answer = data.get("answer", "")
        results = data.get("results", [])
        bullets = "\\n".join([f"- {r.get('title')}: {r.get('url')}" for r in results])
        return f"{answer}\\n\\nTop results:\\n{bullets}"
    except Exception as e:
        return f"Web search error: {e}"
"""
open(os.path.join(root, "web_tools.py"), "w").write(web_tools)

# ---------------------- gen_data.py ----------------------
gen_data = """\
import os, random
import pandas as pd
from faker import Faker
from numpy.random import default_rng

OUT_PATH = os.path.join(os.path.dirname(__file__), "data", "employee_data_5000.csv")

def main(n=5000, seed=42):
    fake = Faker()
    rng = default_rng(seed)
    departments = ["Engineering", "HR", "Finance", "Sales", "Support", "Operations"]
    jobs = {
        "Engineering": ["Software Engineer", "Data Engineer", "DevOps", "QA Analyst"],
        "HR": ["HR Generalist", "Recruiter", "HR Manager"],
        "Finance": ["Accountant", "Financial Analyst", "Payroll Specialist"],
        "Sales": ["Account Exec", "Sales Rep", "BD Manager"],
        "Support": ["Support Agent", "Senior Support", "Helpdesk"],
        "Operations": ["Ops Analyst", "Ops Manager", "Coordinator"]
    }
    banks = ["Access Bank", "GTBank", "First Bank", "UBA", "Zenith Bank"]
    pay_days = [25, 28, 30]

    rows = []
    for i in range(1, n+1):
        dept = random.choice(departments)
        job = random.choice(jobs[dept])
        name = fake.name()
        email = fake.unique.email()
        gross = rng.integers(150000, 1500000)  # Naira
        tax = int(gross * rng.uniform(0.05, 0.18))
        pension = int(gross * rng.uniform(0.05, 0.10))
        health = rng.integers(5000, 25000)
        other = rng.integers(0, 30000)
        overtime_hours = rng.integers(0, 60)
        overtime_rate = rng.integers(1500, 6000)
        bonus = rng.integers(0, 150000)
        leave_days = rng.integers(0, 25)
        bank_name = random.choice(banks)
        bank_account = str(rng.integers(1000000000, 9999999999))
        tax_id = f"TAX-{rng.integers(100000,999999)}"
        pay_cycle_day = random.choice(pay_days)
        pay_period = "Monthly"

        rows.append({
            "id": i,
            "name": name,
            "email": email,
            "department": dept,
            "job_title": job,
            "gross_salary": gross,
            "tax": tax,
            "pension": pension,
            "health_insurance": health,
            "deductions_other": other,
            "overtime_hours": overtime_hours,
            "overtime_rate": overtime_rate,
            "bonus": bonus,
            "leave_days": leave_days,
            "bank_name": bank_name,
            "bank_account": bank_account,
            "tax_id": tax_id,
            "pay_cycle_day": pay_cycle_day,
            "pay_period": pay_period
        })

    df = pd.DataFrame(rows)
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    df.to_csv(OUT_PATH, index=False)
    print(f"Wrote {len(df)} rows to {OUT_PATH}")

if __name__ == "__main__":
    main()
"""
open(os.path.join(root, "gen_data.py"), "w").write(gen_data)

# ---------------------- app.py (Streamlit main) ----------------------
app_py = """\
import os, re, json
import streamlit as st
from dotenv import load_dotenv
from openai import OpenAI
from model_router import pick_model, AVAILABLE_MODELS, together_client
from payroll_tools import (
    get_employee_by_id, get_employee_by_email, salary_breakdown, format_payslip,
    next_pay_date, update_bank_info, update_tax_id, adjust_leave_days,
    overtime_summary, bonus_summary, anomaly_checks
)
from web_tools import web_search

load_dotenv()

st.set_page_config(page_title="Payroll Agent (Together API, 4 models)", page_icon="💼", layout="wide")
st.title("💼 Payroll Automation Agent — Together API (4-Model)")

# Sidebar controls
with st.sidebar:
    st.subheader("🔧 Agent Settings")
    agentic = st.toggle("Agentic auto-routing", value=True, help="Let the agent pick the best model automatically.")
    manual_model_key = None
    if not agentic:
        manual_model_key = st.selectbox("Manual model", list(AVAILABLE_MODELS.keys()), index=list(AVAILABLE_MODELS.keys()).index("llama"))
    enable_web = st.toggle("Enable Web Search (Tavily)", value=False)
    st.markdown("---")
    st.caption("Set TOGETHER_API_KEY in .env. Optional: TAVILY_API_KEY for web search.")

# State
if "messages" not in st.session_state:
    st.session_state.messages = []
if "whoami" not in st.session_state:
    st.session_state.whoami = None  # Selected employee

# Login / Identify employee
st.markdown("### Identify Employee (ID or Email)")
c1, c2, c3 = st.columns([1,1,1])
with c1:
    emp_id = st.text_input("Employee ID", placeholder="e.g. 123")
with c2:
    emp_email = st.text_input("Employee Email", placeholder="e.g. ada@example.com")
with c3:
    if st.button("🔍 Lookup"):
        emp = None
        if emp_id.strip().isdigit():
            emp = get_employee_by_id(int(emp_id.strip()))
        if not emp and emp_email.strip():
            emp = get_employee_by_email(emp_email.strip())
        st.session_state.whoami = emp
        if emp:
            st.success(f"Found: {emp['name']} (ID {emp['id']}) — {emp['department']} / {emp['job_title']}")
        else:
            st.error("Employee not found.")

# Chat history display
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# OpenAI client (Together)
client = together_client()

SYSTEM_PROMPT = (
    "You are a secure payroll assistant for a Nigerian company. "
    "Capabilities: payslips, salary breakdowns, pay date notices, leave balances, overtime/bonus, "
    "bank/tax updates (always confirm before changes), anomaly checks, FAQs. "
    "Keep answers concise, include Naira symbols ₦ and commas. "
    "If a tool result is provided, summarize it clearly. "
    "If employee identity is missing for a request that needs it, ask for ID or email."
)

# Intent classification (simple keywords; extend as needed)
def classify_intent(text: str) -> str:
    t = text.lower()
    if any(k in t for k in ["payslip", "pay slip"]): return "payslip"
    if any(k in t for k in ["net pay", "salary breakdown", "breakdown", "net salary", "gross"]): return "salary_breakdown"
    if any(k in t for k in ["pay date", "payday", "when will i get paid"]): return "pay_date"
    if any(k in t for k in ["leave balance", "leave days", "deduct leave", "add leave"]): return "leave"
    if any(k in t for k in ["update bank", "bank account", "change bank"]): return "update_bank"
    if any(k in t for k in ["update tax", "tin", "tax id"]): return "update_tax"
    if "overtime" in t: return "overtime"
    if "bonus" in t: return "bonus"
    if any(k in t for k in ["anomaly", "error", "issue in payroll"]): return "anomaly"
    if any(k in t for k in ["policy", "faq", "handbook"]): return "faq"
    if "search" in t: return "web_search"
    return "general"

def stream_llm_reply(system_prompt: str, user_prompt: str, tool_context: str | None, agentic: bool, manual_choice: str | None):
    model = pick_model(user_prompt, manual_choice, agentic)
    msgs = [{"role": "system", "content": system_prompt}]
    if tool_context:
        msgs.append({"role": "assistant", "content": tool_context})
    msgs.append({"role": "user", "content": user_prompt})

    # Stream tokens
    with st.chat_message("assistant"):
        box = st.empty()
        full = ""
        with client.chat.completions.stream(model=model, messages=msgs) as stream:
            for event in stream:
                if event.type == "token":
                    full += event.token
                    box.markdown(full)
                elif event.type == "error":
                    full += f"\\n[Error: {event.error}]"
                    box.markdown(full)
        st.session_state.messages.append({"role": "assistant", "content": full})

def require_emp():
    emp = st.session_state.whoami
    if not emp:
        st.warning("Please identify an employee (ID or Email) first.")
        return None
    return emp

# Input
if prompt := st.chat_input("Ask about payslips, net pay, leave, overtime, bank/tax updates, policies, or type 'search: <query>'"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Route by intent
    intent = classify_intent(prompt)
    tool_context = None

    if intent in {"payslip", "salary_breakdown", "pay_date", "leave", "update_bank", "update_tax", "overtime", "bonus", "anomaly"}:
        emp = require_emp()
        if emp:
            if intent == "payslip":
                tool_context = "TOOL_RESULT:\\n" + format_payslip(emp)
            elif intent == "salary_breakdown":
                b = salary_breakdown(emp)
                tool_context = "TOOL_RESULT:\\n" + json.dumps(b, indent=2)
            elif intent == "pay_date":
                tool_context = f"TOOL_RESULT:\\nNext pay date: {next_pay_date(emp)}"
            elif intent == "leave":
                # Detect 'add' or 'deduct' pattern e.g., 'deduct 2 days'
                m = re.search(r"(add|deduct)\\s+(\\d+)\\s+day", prompt.lower())
                if m:
                    sign = 1 if m.group(1) == "add" else -1
                    msg = adjust_leave_days(emp["id"], sign * int(m.group(2)))
                    tool_context = "TOOL_RESULT:\\n" + msg
                else:
                    tool_context = f"TOOL_RESULT:\\nLeave days remaining: {emp.get('leave_days')}"
            elif intent == "update_bank":
                # For safety, only update if explicit details are provided
                m1 = re.search(r"bank\\s+name\\s*:\\s*([^,\\n]+)", prompt, flags=re.I)
                m2 = re.search(r"account\\s*:\\s*(\\d+)", prompt, flags=re.I)
                if m1 or m2:
                    msg = update_bank_info(emp["id"], bank_name=m1.group(1).strip() if m1 else None, bank_account=m2.group(1).strip() if m2 else None)
                    tool_context = "TOOL_RESULT:\\n" + msg
                else:
                    tool_context = "TOOL_RESULT:\\nTo update bank info, please provide 'bank name: <name>, account: <number>'."
            elif intent == "update_tax":
                m = re.search(r"(tin|tax id)\\s*:\\s*([A-Za-z0-9\\-]+)", prompt, flags=re.I)
                if m:
                    msg = update_tax_id(emp["id"], m.group(2))
                    tool_context = "TOOL_RESULT:\\n" + msg
                else:
                    tool_context = "TOOL_RESULT:\\nTo update tax ID, please provide 'tax id: <value>'."
            elif intent == "overtime":
                tool_context = "TOOL_RESULT:\\n" + overtime_summary(emp)
            elif intent == "bonus":
                tool_context = "TOOL_RESULT:\\n" + bonus_summary(emp)
            elif intent == "anomaly":
                issues = anomaly_checks(emp)
                tool_context = "TOOL_RESULT:\\n" + ("\\n".join(f"- {x}" for x in issues) if issues else "No anomalies detected.")
    elif intent == "web_search" and enable_web:
        q = prompt.replace("search", "", 1).replace(":", "").strip()
        res = web_search(q)
        tool_context = "TOOL_RESULT:\\n" + res
    elif intent == "web_search" and not enable_web:
        tool_context = "TOOL_RESULT:\\nWeb search is disabled. Toggle it in the sidebar."

    # Generate LLM reply (with streaming)
    stream_llm_reply(SYSTEM_PROMPT, prompt, tool_context, agentic=agentic, manual_choice=manual_model_key)


# ---------------------- README.md ----------------------
readme = """\
# Payroll Automation Agent — Together API (4-Model)

This project is a **Streamlit** payroll assistant that supports:
- ✅ Multi-model routing with **Together API** (DeepSeek 70B, Exaone Deep 32B, Exaone 3.5 32B Instruct, Llama 3.3 70B Turbo)
- ✅ **Agentic** (auto) or **Manual** model selection
- ✅ **Streaming** responses (token-by-token)
- ✅ Tooling: payslip generation, salary breakdown, pay date, leave updates, bank/tax updates, overtime/bonus, anomaly checks
- ✅ **5,000-row** synthetic dataset (realistic Nigerian payroll fields)
- ✅ Optional **Web Search** via Tavily

## Setup

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt

cp .env.example .env
# Edit .env and set TOGETHER_API_KEY (and optionally TAVILY_API_KEY)
