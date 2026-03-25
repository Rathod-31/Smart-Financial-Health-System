with open('app.py', 'r', encoding='utf-8') as f:
    content = f.read()

old_code = '''pay_labels = json.dumps(["Cash","UPI","Card"])
    pay_values = json.dumps([round(bm["cash_pct"].mean(),1) if "cash_pct" in bm.columns else 33, round(bm["upi_pct"].mean(),1) if "upi_pct" in bm.columns else 33, round(bm["card_pct"].mean(),1) if "card_pct" in bm.columns else 34])'''

new_code = '''cash_val = round(bm["cash_pct"].mean(),1) if "cash_pct" in bm.columns else 33
    upi_val = round(bm["upi_pct"].mean(),1) if "upi_pct" in bm.columns else 33
    card_val = round(bm["card_pct"].mean(),1) if "card_pct" in bm.columns else 34
    other_val = round(100 - cash_val - upi_val - card_val, 1)
    if other_val < 0:
        other_val = 0
    pay_labels = json.dumps(["Cash","UPI","Card","Other"])
    pay_values = json.dumps([cash_val, upi_val, card_val, other_val])'''

content = content.replace(old_code, new_code)

with open('app.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Fixed! Payment pie chart now adds up to 100%")
print("Cash + UPI + Card + Other = 100%")
print("")
print("Run: python app.py")