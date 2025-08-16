# ---------------------- gen_data.py ----------------------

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
