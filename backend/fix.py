import re
with open("app.py", "r", encoding="utf-8") as f:
    content = f.read()

# Remove the inner app.run block
content = re.sub(r'if __name__ == \'_*main_*\':\s+app\.run\(debug=True, port=5000\)', '', content)

# Append to end
content = content.replace("    })", "    })\n\nif __name__ == '__main__':\n    app.run(debug=True, port=5000)\n")

with open("app.py", "w", encoding="utf-8") as f:
    f.write(content)
