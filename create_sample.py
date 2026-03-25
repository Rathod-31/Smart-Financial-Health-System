import pandas as pd
import numpy as np
import random
import os

random.seed(42)
np.random.seed(42)

os.makedirs("sample_data", exist_ok=True)

print("Creating 3 sample business datasets...")
print("")

# ============================================
# SAMPLE 1: Small Chai Shop (Simple)
# ============================================
dates = pd.date_range("2024-01-01", "2024-12-31", freq="D")
rows = []
for d in dates:
    base = 3000
    if d.weekday() >= 5:
        base = 4500
    if d.month in [11, 12]:
        base = base * 1.3
    if d.month in [7, 8]:
        base = base * 0.7
    revenue = round(base * random.uniform(0.6, 1.4))
    if random.random() < 0.03:
        revenue = round(revenue * 0.2)
    if random.random() < 0.02:
        revenue = round(revenue * 2.5)
    rows.append({"date": d.strftime("%d-%m-%Y"), "daily_sales": revenue})

df1 = pd.DataFrame(rows)
df1.to_csv("sample_data/chai_shop_sales.csv", index=False)
print("Created: sample_data/chai_shop_sales.csv")
print("  Rows: " + str(len(df1)))
print("  A simple chai shop with date and daily sales")
print("")

# ============================================
# SAMPLE 2: Grocery Store (Medium detail)
# ============================================
dates = pd.date_range("2024-01-01", "2024-12-31", freq="D")
rows = []
for d in dates:
    base_rev = 15000
    if d.weekday() >= 5:
        base_rev = 22000
    if d.month in [10, 11, 12]:
        base_rev = base_rev * 1.4
    if d.month in [6, 7, 8]:
        base_rev = base_rev * 0.75
    revenue = round(base_rev * random.uniform(0.5, 1.5))
    expenses = round(revenue * random.uniform(0.55, 0.75))
    if d.day == 1:
        expenses = expenses + 20000 + 52000
    profit = revenue - expenses
    customers = random.randint(30, 80)
    payment = random.choice(["Cash", "UPI", "Cash", "UPI", "Card", "Cash"])
    if random.random() < 0.04:
        revenue = round(revenue * 0.15)
        profit = revenue - expenses
    if random.random() < 0.02:
        revenue = round(revenue * 2.8)
        profit = revenue - expenses
    rows.append({
        "date": d.strftime("%Y-%m-%d"),
        "revenue": revenue,
        "expenses": expenses,
        "profit": profit,
        "num_customers": customers,
        "payment_mode": payment,
        "category": random.choice(["Grocery", "Dairy", "FMCG", "Grocery", "Grocery"]),
    })

df2 = pd.DataFrame(rows)
df2.to_csv("sample_data/grocery_store_data.csv", index=False)
print("Created: sample_data/grocery_store_data.csv")
print("  Rows: " + str(len(df2)))
print("  Grocery store with revenue, expenses, profit, customers")
print("")

# ============================================
# SAMPLE 3: Beauty Salon (Messy data like real)
# ============================================
dates = pd.date_range("2024-01-01", "2024-12-31", freq="D")
rows = []
for d in dates:
    if d.weekday() == 0:
        if random.random() < 0.7:
            continue
    base = 8000
    if d.weekday() >= 5:
        base = 15000
    if d.month in [10, 11, 12]:
        base = base * 1.5
    if d.month in [7, 8]:
        base = base * 0.6
    total_sales = round(base * random.uniform(0.4, 1.6))
    if random.random() < 0.05:
        total_sales = round(total_sales * 0.1)
    if random.random() < 0.03:
        total_sales = round(total_sales * 3.0)
    date_formats = ["%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y"]
    date_str = d.strftime(random.choice(date_formats))
    amount_formats = [str(total_sales), "Rs." + str(total_sales), "Rs " + str(total_sales), str(total_sales) + "/-"]
    amount_str = random.choice(amount_formats)
    service = random.choice(["Haircut", "Facial", "Hair Color", "Waxing", "Haircut", "Haircut", "Pedicure", "Bridal"])
    staff = random.choice(["Priya", "Kavita", "Rina", "priya", "KAVITA", None, ""])
    rows.append({
        "Date": date_str,
        "Total Sales": amount_str,
        "Service Type": service,
        "Staff": staff,
        "Remarks": random.choice([None, None, None, "", "walk-in", "regular", "appointment", "CASH", "upi"]),
    })

df3 = pd.DataFrame(rows)
df3.to_csv("sample_data/salon_messy_data.csv", index=False)
print("Created: sample_data/salon_messy_data.csv")
print("  Rows: " + str(len(df3)))
print("  Salon with MESSY data (different date formats, Rs symbols)")
print("")

# ============================================
# SAMPLE 4: Online Store (Detailed)
# ============================================
dates = pd.date_range("2024-01-01", "2024-12-31", freq="D")
rows = []
for d in dates:
    base = 25000
    if d.weekday() >= 5:
        base = 35000
    if d.month in [11, 12]:
        base = base * 1.6
    if d.month in [1, 2]:
        base = base * 0.8
    if d.month in [7]:
        base = base * 0.65
    revenue = round(base * random.uniform(0.5, 1.5))
    orders = random.randint(15, 60)
    avg_order = round(revenue / orders, 2)
    returns_count = random.randint(0, 5)
    return_amount = returns_count * random.randint(200, 800)
    net_revenue = revenue - return_amount
    shipping_cost = orders * random.randint(40, 80)
    platform_fee = round(revenue * 0.05)
    cogs = round(revenue * random.uniform(0.4, 0.55))
    net_profit = net_revenue - shipping_cost - platform_fee - cogs
    if random.random() < 0.03:
        revenue = round(revenue * 0.1)
        net_revenue = revenue
        net_profit = revenue - cogs
    channel = random.choice(["Website", "App", "WhatsApp", "Instagram", "Website", "App"])
    rows.append({
        "date": d.strftime("%Y-%m-%d"),
        "gross_revenue": revenue,
        "returns": return_amount,
        "net_revenue": net_revenue,
        "total_orders": orders,
        "avg_order_value": avg_order,
        "shipping_cost": shipping_cost,
        "platform_fee": platform_fee,
        "cost_of_goods": cogs,
        "net_profit": net_profit,
        "channel": channel,
    })

df4 = pd.DataFrame(rows)
df4.to_csv("sample_data/online_store_data.csv", index=False)
print("Created: sample_data/online_store_data.csv")
print("  Rows: " + str(len(df4)))
print("  Online store with revenue, orders, returns, shipping, profit")
print("")

print("=" * 50)
print("  4 SAMPLE FILES CREATED!")
print("=" * 50)
print("")
print("  sample_data/chai_shop_sales.csv      - Simple (2 columns)")
print("  sample_data/grocery_store_data.csv    - Medium (7 columns)")
print("  sample_data/salon_messy_data.csv      - Messy (5 columns)")
print("  sample_data/online_store_data.csv     - Detailed (11 columns)")
print("")
print("  Upload any of these on http://127.0.0.1:5000/upload")
print("")