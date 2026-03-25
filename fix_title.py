import os

with open('app.py', 'r', encoding='utf-8') as f:
    content = f.read()

content = content.replace('SME Business Health Dashboard', 'Smart Financial Health System for Small Business')
content = content.replace('SME Business Health Platform', 'Smart Financial Health System for Small Business')
content = content.replace('SME Health Platform', 'Smart Financial Health System')

with open('app.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('Updated: app.py')

for filename in os.listdir('templates'):
    if filename.endswith('.html'):
        filepath = os.path.join('templates', filename)
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        content = content.replace('SME Business Health Platform', 'Smart Financial Health System for Small Business')
        content = content.replace('SME Health Platform', 'Smart Financial Health System')
        content = content.replace('SME Health', 'Smart Financial Health')
        content = content.replace('SME Business Health', 'Smart Financial Health')
        content = content.replace('Nebulon 26 Hackathon', 'Nebulon 26 Hackathon | Smart Financial Health System')
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        print('Updated: templates/' + filename)

print('')
print('All titles changed!')