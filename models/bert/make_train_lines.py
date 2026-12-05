"""
make_train_lines.py - BERT part step 1 of 4 (PP-04), we make practice lines that teach BERT the label types.

Each line look like what the scanner read around a date: date line first, then
the 3 lines nearest to it, joined with " | ". For example:
    2022.08.31 | Best before: | NET WT 500g | KEEP REFRIGERATED   ->  best_before

No public dataset have these label types, so we make up the lines from keyword
lists, the date formats we saw in the ExpDate photos, other package text, and
OCR-style typos. BERT also learn from real labelled lines (see
collect_real_lines.py and train_bert.py).

What we do in this file:
  Step 1: settings - label types, keywords and other package text.
  Step 2: helper functions to make random dates, label words and OCR typos.
  Step 3: make_example build one practice line: date line, then 3 nearby lines.
  Step 4: fix the randomness, so every run make same lines.
  Step 5: make 1000 lines for each of the 5 label types and mix them.
  Step 6: save them to models/bert/data/train_lines.csv.
  Step 7: print a few examples and the counts.

Run from the project folder:
    backend/.venv/bin/python models/bert/make_train_lines.py
"""

import csv
import os
import random

# -------------------------------------------------------------------
# SETTINGS - label types, keywords and other package text
# -------------------------------------------------------------------
# Step 1: settings - label types, keywords and other package text
BERT_DIR = os.path.dirname(os.path.abspath(__file__))
TRAIN_FILE = os.path.join(BERT_DIR, "data", "train_lines.csv")

LINES_PER_TYPE = 1000
SEPARATOR = " | "      # between date line and each nearby line (read_date.py label_text join real lines same)

# 1.1: the label types the team agreed on, in the order BERT number them (0 to 4).
LABEL_TYPES = ["expiration", "best_before", "sell_by", "manufacturing", "other"]

# 1.2: the words that mark each label type ("other" have none). "USE BY" count as
# expiration, same as in the team scan examples.
KEYWORDS = {
    "expiration": ["EXP", "EXP.", "EXP DATE", "EXP. DATE", "EXPIRY", "EXPIRY DATE", "EXPIRES",
                   "EXPIRES ON", "EXPIRATION DATE", "USE BY", "USE-BY", "USE BEFORE", "CONSUME BY"],
    "best_before": ["BEST BEFORE", "BEST BEFORE END", "BEST BY", "BEST IF USED BY", "BEST IF USED BEFORE",
                    "BEST WHEN USED BY", "BB", "BBE", "ENJOY BY"],
    "sell_by": ["SELL BY", "SELL-BY", "SELL BEFORE", "DISPLAY UNTIL"],
    "manufacturing": ["MFG", "MFG DATE", "MFD", "MANUFACTURED ON", "DATE OF MANUFACTURE",
                      "PROD", "PRO", "PROD DATE", "PRODUCED ON", "PRODUCTION DATE", "MADE ON", "PACKED ON",
                      "PACK DATE", "PKD"],
}
# "MANUFACTURED" alone is not a label word: on US packages it is mostly a maker
# line, like "MANUFACTURED FOR ACME FOODS" (see OTHER_LINES).

# 1.3: other text we find on packages, with no label-type words. Some look a bit like
# dates or keywords on purpose ("USE WITHIN", "MADE IN", lot numbers).
OTHER_LINES = [
    "NET WT 16 OZ (454g)", "NET WT 500g", "1.5 L", "KEEP REFRIGERATED", "KEEP FROZEN",
    "STORE IN A COOL DRY PLACE", "INGREDIENTS: SUGAR, SALT", "MADE IN USA", "PRODUCT OF ITALY",
    "DISTRIBUTED BY ACME FOODS", "NUTRITION FACTS", "CALORIES 120", "LOT 21345B", "L2134 08:56",
    "BATCH 278", "1802 0745", "www.acmefoods.com", "1-800-555-0199", "SERVING SIZE 1 CUP", "ORGANIC",
    "GLUTEN FREE", "PLEASE RECYCLE", "SHAKE WELL", "ONCE OPENED USE WITHIN 3 DAYS", "PRICE $3.99",
    "PASTEURIZED", "WHOLE MILK", "NO ADDED SUGAR", "18 g (1.5 g x 12)", "69.2%", "5.3g", "Fat 8g 10%",
    "NEW YORK, NY 10001", "SINCE 1845", "ITEM 40312", "UPC 0 12345 67890 5", "CONTAINS: MILK, SOY",
    "MANUFACTURED FOR ACME FOODS", "MANUFACTURED BY ACME FOODS INC.", "PRODUCED BY ACME DAIRY",
    "PACKED BY ACME FOODS", "MADE BY ACME BAKERY", "DIST. BY ACME FOODS",
]

MONTH_NAMES = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]

# 1.4: OCR often mix up these look-alike characters.
LOOK_ALIKES = {"O": "0", "0": "O", "I": "1", "1": "I", "S": "5", "5": "S", "B": "8", "8": "B", "G": "6", "Z": "2"}


# -------------------------------------------------------------------
# HELPER FUNCTIONS
# -------------------------------------------------------------------
# Step 2: helper functions to make random dates, label words and OCR typos
# 2.1: write a random date
def random_date_text():
    """Write a random date in one of the formats we saw on real packages."""
    # 2.1.1: pick a random year, month and day
    year = random.randint(2019, 2029)
    month = random.randint(1, 12)
    day = random.randint(1, 28)
    short_year = year % 100
    month_name = MONTH_NAMES[month - 1]
    # 2.1.2: write it in one random format. :02d write a number with 2 digits, so 3 become 03.
    formats = [
        f"{year}.{month:02d}.{day:02d}",            # 2025.01.28 (the most common)
        f"{year}.{month:02d}.{day:02d}",
        f"{short_year:02d}.{month:02d}.{day:02d}",  # 25.01.28
        f"{day:02d}.{month:02d}.{short_year:02d}",  # 28.01.25
        f"{day:02d}.{month:02d}.{year}",            # 28.01.2025
        f"{day:02d}/{month:02d}/{year}",            # 28/01/2025
        f"{year}/{month:02d}/{day:02d}",            # 2025/01/28
        f"{month:02d}/{day:02d}/{short_year:02d}",  # 01/28/25
        f"{year}-{month:02d}-{day:02d}",            # 2025-01-28
        f"{day:02d} {month:02d} {year}",            # 28 01 2025
        f"{year} {month:02d} {day:02d}",            # 2025 01 28
        f"{month:02d}/{year}",                      # 01/2025
        f"{day:02d} {month_name} {year}",           # 28 JAN 2025
        f"{month_name} {day:02d} {year}",           # JAN 28 2025
    ]
    return random.choice(formats)


# 2.2: a line with only a label word
def keyword_line(label_type):
    """Make a line that is only a label word, like "BEST BEFORE:"."""
    return random.choice(KEYWORDS[label_type]) + random.choice(["", ":", " :", "."])


# 2.3: a label word and its date on one line
def keyword_with_date(label_type):
    """Make label word and its date on one line, like "EXP 2021.11.17"."""
    keyword = random.choice(KEYWORDS[label_type])
    return keyword + random.choice([" ", ": ", ":", " : "]) + random_date_text()


# 2.4: add OCR-style typos to a line
def add_typos(text):
    """Make about half the lines look like a little bit wrong OCR read."""
    # 2.4.1: half the time we keep the line clean
    if random.random() < 0.5:
        return text
    # 2.4.2: go through each character, sometimes swap it with look-alike or drop it
    letters = list(text)
    for i in range(len(letters)):
        chance = random.random()
        if chance < 0.03 and letters[i].upper() in LOOK_ALIKES:
            letters[i] = LOOK_ALIKES[letters[i].upper()]   # a look-alike swap
        elif chance < 0.05:
            letters[i] = ""                                # a dropped character
    # 2.4.3: sometimes lose all spaces, sometimes change to Title Case
    text = "".join(letters)
    if random.random() < 0.15:
        text = text.replace(" ", "")                       # lost spaces
    if random.random() < 0.3:
        text = text.title()                                # "Best Before" instead of "BEST BEFORE"
    return text


# Step 3: make_example build one practice line: date line, then 3 nearby lines
def make_example(label_type):
    """Make one practice line for a label type: date line, then 3 nearby lines."""
    # 3.1: start with 3 random other package lines as the nearby lines
    nearby = random.sample(OTHER_LINES, 3)
    other_types = [t for t in KEYWORDS if t != label_type]

    # 3.2: make the date line and put label words in the right spots
    if label_type == "other":
        # A date with no label word near it. Sometimes a nearby line is a
        # different date with its own label word, that one don't count.
        date_line = random_date_text()
        if random.random() < 0.3:
            nearby[random.randint(0, 2)] = keyword_with_date(random.choice(list(KEYWORDS)))
    elif random.random() < 0.5:
        # Label word is on the date line itself, like "EXP 2021.11.17".
        date_line = keyword_with_date(label_type)
        if random.random() < 0.3:
            # A nearby label word for something else don't change the answer,
            # because the date line own word come first.
            spot = random.randint(0, 2)
            if random.random() < 0.5:
                nearby[spot] = keyword_line(random.choice(other_types))
            else:
                nearby[spot] = keyword_with_date(random.choice(other_types))
    else:
        # Label word is on its own line near the date, like "BEST BEFORE:".
        date_line = random_date_text()
        keyword_spot = random.randint(0, 2)
        nearby[keyword_spot] = keyword_line(label_type)
        if keyword_spot < 2 and random.random() < 0.3:
            # A label word more far away don't change the answer: the nearest one decide.
            nearby[random.randint(keyword_spot + 1, 2)] = keyword_line(random.choice(other_types))
        elif random.random() < 0.3:
            # Another date with its own label word also don't change the answer.
            other_spots = [0, 1, 2]
            other_spots.remove(keyword_spot)
            nearby[random.choice(other_spots)] = keyword_with_date(random.choice(other_types))

    # 3.3: add OCR typos to each line and join them with " | "
    lines = [date_line] + nearby
    noisy_lines = []
    for line in lines:
        noisy_lines.append(add_typos(line))
    return SEPARATOR.join(noisy_lines)


# -------------------------------------------------------------------
# MAKE AND SAVE THE LINES
# -------------------------------------------------------------------
if __name__ == "__main__":
    # Step 4: fix the randomness, so every run make same lines
    random.seed(0)

    # Step 5: make 1000 lines for each of the 5 label types and mix them.
    # Same number of lines for every label type.
    rows = []
    for label_type in LABEL_TYPES:
        for _ in range(LINES_PER_TYPE):
            rows.append([make_example(label_type), label_type])
    random.shuffle(rows)

    # Step 6: save them to models/bert/data/train_lines.csv.
    # The CSV file have a text column and a label column.
    os.makedirs(os.path.dirname(TRAIN_FILE), exist_ok=True)
    with open(TRAIN_FILE, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["text", "label"])
        writer.writerows(rows)

    # Step 7: print a few examples and the counts
    for text, label_type in rows[:8]:
        print(f"{label_type:14} {text}")
    print()
    print("Lines:", len(rows), "|", LINES_PER_TYPE, "for each of", len(LABEL_TYPES), "label types")
    print("Saved to", TRAIN_FILE)
