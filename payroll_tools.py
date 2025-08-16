# ---------------------- payroll_tools.py ----------------------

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
        hit = chunk[chunk["email"].fillna("").str.lower() == email]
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
    acct = str(emp.get("bank_account") or "").strip()
    if acct.isdigit() and len(acct) >= 4:
        acct_mask = "****" + acct[-4:]
    elif len(acct) >= 4:
        acct_mask = "****" + acct[-4:]  # still mask non-digit accounts
    else:
        acct_mask = acct or "N/A"
    return (
        f"Payslip for {emp.get('name')} (ID: {emp.get('id')})\n"
        f"Department: {emp.get('department')} | Role: {emp.get('job_title')}\n"
        f"Pay Period: {emp.get('pay_period')} | Cycle Day: {emp.get('pay_cycle_day')}\n"
        f"-------------------------------------------\n"
        f"Gross Salary: ₦{b['gross']:,}\n"
        f"  Tax: ₦{b['tax']:,} | Pension: ₦{b['pension']:,} | Health: ₦{b['health']:,}\n"
        f"  Other Deductions: ₦{b['other_deductions']:,}\n"
        f"  Overtime Pay: ₦{b['overtime_pay']:,} | Bonus: ₦{b['bonus']:,}\n"
        f"Net Pay: ₦{b['net']:,}\n"
        f"Leave Days Remaining: {emp.get('leave_days')}\n"
        f"Bank: {emp.get('bank_name')} | Acct: {acct_mask}\n"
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
