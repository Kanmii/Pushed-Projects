# ---------------------- app.py (Streamlit main) - DEBUGGED VERSION ----------------------

import os
import re 
import json
import streamlit as st
from dotenv import load_dotenv
import requests
from openai import OpenAI
from model_router import pick_model, AVAILABLE_MODELS, together_client
from payroll_tools import (
    get_employee_by_id, get_employee_by_email, salary_breakdown, format_payslip,
    next_pay_date, update_bank_info, update_tax_id, adjust_leave_days,
    overtime_summary, bonus_summary, anomaly_checks
)
from web_tools import web_search

# Load environment variables
load_dotenv()

# Debug: Check if API keys are loaded
def debug_environment():
    """Debug function to check environment variables"""
    st.sidebar.subheader("🔍 Debug Info")
    
    together_key = os.getenv("TOGETHER_API_KEY")
    tavily_key = os.getenv("TAVILY_API_KEY")
    
    if together_key:
        st.sidebar.success(f"✅ TOGETHER_API_KEY loaded (ends with: ...{together_key[-4:]})")
    else:
        st.sidebar.error("❌ TOGETHER_API_KEY not found!")
        
    if tavily_key:
        st.sidebar.success(f"✅ TAVILY_API_KEY loaded (ends with: ...{tavily_key[-4:]})")
    else:
        st.sidebar.warning("⚠️ TAVILY_API_KEY not found (web search disabled)")
    
    # Check proxy settings
    http_proxy = os.getenv("HTTP_PROXY") or os.getenv("http_proxy")
    https_proxy = os.getenv("HTTPS_PROXY") or os.getenv("https_proxy")
    
    if http_proxy or https_proxy:
        st.sidebar.warning(f"⚠️ Proxy detected: HTTP={http_proxy}, HTTPS={https_proxy}")
    else:
        st.sidebar.info("ℹ️ No proxy settings detected")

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
    
    # Add debug section
    debug_environment()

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
        try:
            if emp_id.strip().isdigit():
                emp = get_employee_by_id(int(emp_id.strip()))
            if not emp and emp_email.strip():
                emp = get_employee_by_email(emp_email.strip())
            st.session_state.whoami = emp
            if emp:
                st.success(f"Found: {emp['name']} (ID {emp['id']}) — {emp['department']} / {emp['job_title']}")
            else:
                st.error("Employee not found.")
        except Exception as e:
            st.error(f"Error looking up employee: {str(e)}")

# Chat history display
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# Initialize OpenAI client with error handling
def get_client():
    """Initialize Together API client with proper error handling"""
    try:
        client = together_client()
        return client
    except Exception as e:
        st.error(f"Failed to initialize Together API client: {str(e)}")
        st.error("Please check your TOGETHER_API_KEY in the .env file")
        return None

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
    """Stream LLM reply with comprehensive error handling"""
    client = get_client()
    if not client:
        st.error("Cannot proceed without a valid API client")
        return
        
    try:
        model = pick_model(user_prompt, manual_choice, agentic)
        st.sidebar.info(f"Using model: {model}")
        
        msgs = [{"role": "system", "content": system_prompt}]
        if tool_context:
            msgs.append({"role": "assistant", "content": tool_context})
        msgs.append({"role": "user", "content": user_prompt})

        # Stream tokens with enhanced error handling
        with st.chat_message("assistant"):
            box = st.empty()
            full = ""
            
            try:
                # Test connection first
                response = client.chat.completions.create(
                    model=model,
                    messages=msgs,
                    stream=True,
                    max_tokens=1000,
                    temperature=0.7
                )
                
                for chunk in response:
                    if chunk.choices[0].delta.content is not None:
                        content = chunk.choices[0].delta.content
                        full += content
                        box.markdown(full)
                        
            except requests.exceptions.ProxyError as e:
                error_msg = f"🚫 Proxy Error: {str(e)}\n\nTroubleshooting:\n1. Check your internet connection\n2. If behind corporate firewall, contact IT\n3. Try disabling VPN if using one\n4. Check if Together API is accessible from your network"
                box.error(error_msg)
                full = error_msg
                
            except requests.exceptions.ConnectionError as e:
                error_msg = f"🌐 Connection Error: {str(e)}\n\nPlease check your internet connection and try again."
                box.error(error_msg)
                full = error_msg
                
            except Exception as e:
                error_msg = f"❌ API Error: {str(e)}\n\nThis might be due to:\n- Invalid API key\n- API rate limits\n- Network connectivity issues"
                box.error(error_msg)
                full = error_msg
                
        st.session_state.messages.append({"role": "assistant", "content": full})
        
    except Exception as e:
        st.error(f"Error in stream_llm_reply: {str(e)}")
        st.session_state.messages.append({"role": "assistant", "content": f"Error: {str(e)}"})

def require_emp():
    emp = st.session_state.whoami
    if not emp:
        st.warning("Please identify an employee (ID or Email) first.")
        return None
    return emp

# Test connection button
if st.sidebar.button("🧪 Test API Connection"):
    client = get_client()
    if client:
        try:
            # Simple test call
            test_response = client.chat.completions.create(
                model="meta-llama/Llama-2-7b-chat-hf",
                messages=[{"role": "user", "content": "Hello"}],
                max_tokens=10
            )
            st.sidebar.success("✅ API connection successful!")
        except Exception as e:
            st.sidebar.error(f"❌ API connection failed: {str(e)}")

# Input
# --- Add this before chat input ---
with st.expander("💡 What you can ask", expanded=False):
    st.markdown("""
    • Payslips  
    • Net pay & salary breakdown  
    • Leave days & overtime  
    • Bank or tax updates  
    • Bonuses or anomalies  
    • HR policies  
    • Search: `search <your query>`
    """)

# --- Chat input (keep it short & clean) ---
if prompt := st.chat_input("Type your question here..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Route by intent
    intent = classify_intent(prompt)
    tool_context = None

    try:
        if intent in {"payslip", "salary_breakdown", "pay_date", "leave",
                      "update_bank", "update_tax", "overtime", "bonus", "anomaly"}:
            emp = require_emp()
            if emp:
                if intent == "payslip":
                    tool_context = "TOOL_RESULT:\n" + format_payslip(emp)
                elif intent == "salary_breakdown":
                    b = salary_breakdown(emp)
                    tool_context = "TOOL_RESULT:\n" + json.dumps(b, indent=2)
                elif intent == "pay_date":
                    tool_context = f"TOOL_RESULT:\nNext pay date: {next_pay_date(emp)}"
                elif intent == "leave":
                    m = re.search(r"(add|deduct)\s+(\d+)\s+day", prompt.lower())
                    if m:
                        sign = 1 if m.group(1) == "add" else -1
                        msg = adjust_leave_days(emp["id"], sign * int(m.group(2)))
                        tool_context = "TOOL_RESULT:\n" + msg
                    else:
                        tool_context = f"TOOL_RESULT:\nLeave days remaining: {emp.get('leave_days')}"
                elif intent == "update_bank":
                    m1 = re.search(r"bank\s+name\s*:\s*([^,\n]+)", prompt, flags=re.I)
                    m2 = re.search(r"account\s*:\s*(\d+)", prompt, flags=re.I)
                    if m1 or m2:
                        msg = update_bank_info(emp["id"],
                                               bank_name=m1.group(1).strip() if m1 else None,
                                               bank_account=m2.group(1).strip() if m2 else None)
                        tool_context = "TOOL_RESULT:\n" + msg
                    else:
                        tool_context = "TOOL_RESULT:\nTo update bank info, please provide 'bank name: <name>, account: <number>'."
                elif intent == "update_tax":
                    m = re.search(r"(tin|tax id)\s*:\s*([A-Za-z0-9\-]+)", prompt, flags=re.I)
                    if m:
                        msg = update_tax_id(emp["id"], m.group(2))
                        tool_context = "TOOL_RESULT:\n" + msg
                    else:
                        tool_context = "TOOL_RESULT:\nTo update tax ID, please provide 'tax id: <value>'."
                elif intent == "overtime":
                    tool_context = "TOOL_RESULT:\n" + overtime_summary(emp)
                elif intent == "bonus":
                    tool_context = "TOOL_RESULT:\n" + bonus_summary(emp)
                elif intent == "anomaly":
                    issues = anomaly_checks(emp)
                    tool_context = "TOOL_RESULT:\n" + (
                        "\n".join(f"- {x}" for x in issues) if issues else "No anomalies detected."
                    )

        elif intent == "web_search" and enable_web:
            q = prompt.replace("search", "", 1).replace(":", "").strip()
            try:
                res = web_search(q)
                tool_context = "TOOL_RESULT:\n" + res
            except Exception as e:
                tool_context = f"TOOL_RESULT:\nWeb search failed: {str(e)}"
        elif intent == "web_search" and not enable_web:
            tool_context = "TOOL_RESULT:\nWeb search is disabled. Toggle it in the sidebar."

    except Exception as e:
        st.error(f"Error processing request: {str(e)}")
        st.session_state.messages.append({"role": "assistant", "content": f"Error processing request: {str(e)}"})