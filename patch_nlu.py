from pathlib import Path
import re

p = Path("src/nlu_extractor.py")
text = p.read_text(encoding="utf-8")

fn = '''def extract_expense(text: str) -> Dict[str, Any]:
    """Extract expense amounts or flag invalid/negative expense inputs."""
    neg = re.search(r"(?<![A-Za-z0-9_])-\\s*([0-9][0-9,]*(?:\\.[0-9]{1,2})?)", text)
    if neg:
        return {"expense_amount": None, "invalid_expense": "-" + neg.group(1).replace(",", "")}

    for m in re.finditer(r"([0-9][0-9,]*(?:\\.[0-9]{1,2})?)(?:\\s*(k|thousand|lakh|lac|lakhs|lacs))?", text, re.IGNORECASE):
        start, end = m.span(1)
        if (start > 0 and text[start - 1] in ("-", "/")) or (end < len(text) and text[end] in ("-", "/")):
            continue
        prefix = text[max(0, start - 25):start]
        if not re.search(r"(rs\\.?|inr|\\$|[^\\x00-\\x7F]|\\b(bill|expense|expenses|cost|amount|estimate|estimated|for)\\b)", prefix, re.IGNORECASE):
            continue
        val = _apply_scale(float(m.group(1).replace(",", "")), m.group(2))
        if val <= 0:
            return {"expense_amount": None, "invalid_expense": str(val)}
        return {"expense_amount": val, "invalid_expense": None}

    return {"expense_amount": None, "invalid_expense": None}


'''

s_idx = text.index("def extract_expense(")
e_idx = text.index("def extract_policy_id(")
p.write_text(text[:s_idx] + fn + text[e_idx:], encoding="utf-8")
print("Patched extract_expense.")
