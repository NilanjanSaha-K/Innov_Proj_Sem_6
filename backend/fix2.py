import re

with open("app.py", "r", encoding="utf-8") as f:
    text = f.read()

# Aggressively remove all instances of the block (handles different whitespaces)
pattern = r"if __name__ == '__main__':\s*app\.run\(debug=True,\s*port=5000\)"
text = re.sub(pattern, "", text)

# Just in case there are orphaned "if __name__" lines without app.run
text = re.sub(r"if __name__ == '__main__':\s*", "", text)

# Remove trailing whitespace at end of file
text = text.rstrip()

# Ensure we have exactly one at the bottom
text += "\n\nif __name__ == '__main__':\n    app.run(debug=True, port=5000)\n"

with open("app.py", "w", encoding="utf-8") as f:
    f.write(text)
