with open('templates/business.html', 'r', encoding='utf-8') as f:
    content = f.read()

content = content.replace(
    'backgroundColor:["#2e7d32","#1565c0","#c62828"]',
    'backgroundColor:["#2e7d32","#1565c0","#c62828","#9e9e9e"]'
)

with open('templates/business.html', 'w', encoding='utf-8') as f:
    f.write(content)

print("Fixed! Pie chart now has 4 colors:")
print("  Green = Cash")
print("  Blue = UPI")
print("  Red = Card")
print("  Gray = Other")