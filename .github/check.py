import json
import re
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
errors = []


def prose(path):
    return re.sub(r"^```.*?^```$", "", path.read_text(), flags=re.M | re.S)


def anchors(path):
    found = set()
    for heading in re.findall(r"^#+ (.+)$", prose(path), re.M):
        slug = anchor = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        repeat = 0
        while anchor in found:
            repeat += 1
            anchor = f"{slug}-{repeat}"
        found.add(anchor)
    return found


links = 0
for page in sorted(root.rglob("*.md")):
    for link in re.findall(r"(?:\]\(|^ {0,3}\[[^\]]+\]:)\s*<?([^)\s>]+)", prose(page), re.M):
        if re.match(r"\w+:", link):
            continue
        links += 1
        file, _, anchor = link.partition("#")
        target = page.parent / file if file else page
        if not target.exists():
            errors.append(f"{page.relative_to(root)}: no file for {link}")
        elif anchor and anchor not in anchors(target):
            errors.append(f"{page.relative_to(root)}: no heading for {link}")

numbers = json.loads((root / "fixtures/numbers.json").read_text())
for number, text in numbers:
    if type(number) not in (int, float) or not isinstance(text, str):
        errors.append(f"numbers.json: {[number, text]} is not a number and its text")
    elif float(text) != number:
        errors.append(f"numbers.json: {text} does not read back as {number!r}")

commands = (root / "fixtures/layout/store.jsonl").read_text().splitlines()
for line, command in enumerate(commands, 1):
    try:
        parts = json.loads(command)
        if not (parts and isinstance(parts, list) and all(isinstance(part, str) for part in parts)):
            errors.append(f"store.jsonl:{line}: not a command made of strings")
    except ValueError as error:
        errors.append(f"store.jsonl:{line}: {error}")

if not (links and numbers and commands):
    errors.append("found no links, numbers or commands to check")

print(*errors, sep="\n", end="\n" if errors else "")
print(f"{links} links, {len(numbers)} numbers, {len(commands)} commands, {len(errors)} errors")
sys.exit(bool(errors))
