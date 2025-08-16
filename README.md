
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
python -m venv venv
venv\Scripts\activate.bat   # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt

TOGETHER_API_KEY=your_together_api_key_here
# optional:
TAVILY_API_KEY=your_tavily_api_key_here

# Generate the 5,000-row dataset:
python gen_data.py
