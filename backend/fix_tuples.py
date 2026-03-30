with open('app.py', 'r', encoding='utf-8') as f:
    text = f.read()

import re
# Fix cases where }) is separated from , CODE by newlines
text = re.sub(r'\}\)\n+,\s*(\d+[a-zA-Z0-9_\s]*)', r'}), \1', text)

with open('app.py', 'w', encoding='utf-8') as f:
    f.write(text)
