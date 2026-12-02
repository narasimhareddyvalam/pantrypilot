"""Turn the date text read from a package into a YYYY-MM-DD date.

Printed dates come in many orders: 2025.01.28, 28.01.25, 01/28/25, MAY 27 2027.
When the text can be read as more than one real date (21.01.22 could be
22 Jan 2021 or 21 Jan 2022), the date is "unsure" and the app asks the user to
check it, instead of guessing. Numbers with a 1-digit day or month (5/27/2027)
are not trusted either, because OCR often drops a digit; the user types them in.
"""

import calendar
import datetime
import re

# -------------------------------------------------------------------
# SETTINGS
# -------------------------------------------------------------------
MONTH_NAMES = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
               "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
# A whole month name, short or long. \b is a word edge, so "MARINATED" is not March.
MONTH = (r"\b(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|SEPT|OCT|NOV|DEC|JANUARY|FEBRUARY|MARCH|APRIL"
         r"|JUNE|JULY|AUGUST|SEPTEMBER|OCTOBER|NOVEMBER|DECEMBER)\b")
SEP = r"[,./\- ]{1,3}"   # 1 to 3 of , . / - or space between the parts of a date

# The date shapes, tried in this order. ( ) marks the parts that are kept.
# In the month-name shapes, \b keeps each number whole. The number shapes leave
# \b out, because OCR often glues other characters (like Chinese) to the
# digits; readings_of_three_numbers checks how many digits each part has instead.
DAY_MONTHNAME_YEAR = r"\b(\d{1,2})" + SEP + MONTH + SEP + r"(\d{2,4})\b"     # 27 MAY 2027, 27MAY27
MONTHNAME_DAY_YEAR = MONTH + SEP + r"(\d{1,2})" + SEP + r"(\d{2,4})\b"       # MAY 27 2027, MAY 27, 27
MONTHNAME_YEAR = MONTH + SEP + r"(\d{4})\b"                                 # MAY 2027
THREE_NUMBERS = r"(\d{1,4})" + SEP + r"(\d{1,2})" + SEP + r"(\d{1,4})"     # 2025.01.28, 28/01/25, 22 /09 /2021
MONTH_YEAR = r"(\d{1,2})" + SEP + r"(\d{4})"                              # 05/2027
YEAR_MONTH = r"(\d{4})" + SEP + r"(\d{1,2})"                              # 2027.05
# Month and day with no year, like JUN 12 or 12 JUN. Only guess_date uses these.
MONTHNAME_DAY = MONTH + SEP + r"(\d{1,2})\b"                               # JUN 12
DAY_MONTHNAME = r"\b(\d{1,2})" + SEP + MONTH                                # 12 JUN


# -------------------------------------------------------------------
# 1. HELPER FUNCTIONS
# -------------------------------------------------------------------
def full_year(year_text):
    """Turn "27" or "2027" into 2027."""
    year = int(year_text)
    if year < 100:
        year = 2000 + year
    return year


def real_date(year, month, day):
    """True if the day exists in that month (so 2027-02-30 is not real)."""
    if year < 2000 or year > 2099 or month < 1 or month > 12 or day < 1:
        return False
    # monthrange gives (the first weekday, the number of days), so [1] is the number of days.
    return day <= calendar.monthrange(year, month)[1]


def as_text(year, month, day):
    """Write a date as YYYY-MM-DD."""
    return f"{year:04d}-{month:02d}-{day:02d}"


def last_day_of_month(year, month):
    """The last day of a month, for dates printed as month and year only."""
    return as_text(year, month, calendar.monthrange(year, month)[1])


def readings_of_three_numbers(first, middle, last):
    """List every real date that three printed numbers could mean."""
    # A printed day, month or short year has 2 digits, and a long year 4. A part
    # with 1 or 3 digits is most likely an OCR slip (a lost or an extra digit,
    # like 2022.05.3 for 2022.05.31), so no reading is trusted.
    for part in [first, middle, last]:
        if len(part) != 2 and len(part) != 4:
            return []

    readings = []
    if len(first) == 4:
        readings.append((int(first), int(middle), int(last)))              # 2025.01.28
    if len(last) == 4:
        readings.append((int(last), int(middle), int(first)))              # 28.01.2025
        readings.append((int(last), int(first), int(middle)))              # 01/28/2025
    if len(first) == 2 and len(last) == 2:
        readings.append((full_year(first), int(middle), int(last)))        # 25.01.28
        readings.append((full_year(last), int(middle), int(first)))        # 28.01.25
        readings.append((full_year(last), int(first), int(middle)))        # 01/28/25

    real = []
    for year, month, day in readings:
        if real_date(year, month, day) and (year, month, day) not in real:
            real.append((year, month, day))
    return real


# -------------------------------------------------------------------
# 2. READ ONE DATE
# -------------------------------------------------------------------
def read_first_date(text):
    """Read one date in the text (already in capital letters, see parse_date).

    The date shapes are tried in a fixed order: month names first, then numbers.
    Returns (date as YYYY-MM-DD or None, unsure, used). used is the part of
    the text that was read as a date, or "" when the text holds no date.
    """
    # Dates with a month name are never mixed up: 27 MAY 2027, MAY 27 2027.
    # group(1) is the first ( ) from the left, group(2) the second, and so on;
    # the ( ) around the month names in MONTH counts too.
    # [:3] keeps the first 3 letters, so "SEPTEMBER" is looked up as "SEP".
    found = re.search(DAY_MONTHNAME_YEAR, text)
    if found:
        day = int(found.group(1))
        month = MONTH_NAMES[found.group(2)[:3]]
        year = full_year(found.group(3))
        if real_date(year, month, day):
            return as_text(year, month, day), False, found.group(0)
    found = re.search(MONTHNAME_DAY_YEAR, text)
    if found:
        month = MONTH_NAMES[found.group(1)[:3]]
        day = int(found.group(2))
        year = full_year(found.group(3))
        if real_date(year, month, day):
            return as_text(year, month, day), False, found.group(0)
    found = re.search(MONTHNAME_YEAR, text)
    if found:
        month = MONTH_NAMES[found.group(1)[:3]]
        year = int(found.group(2))
        if real_date(year, month, 1):
            return last_day_of_month(year, month), True, found.group(0)

    # Three numbers, like 2025.01.28 or 21.01.22. If the numbers can mean more
    # than one real date, or no date that can be trusted (like 2027.02.30 or
    # 2021.10.2077, probably misreads), the date is unsure and the user checks it.
    found = re.search(THREE_NUMBERS, text)
    if found:
        readings = readings_of_three_numbers(found.group(1), found.group(2), found.group(3))
        if len(readings) == 1:
            year, month, day = readings[0]
            return as_text(year, month, day), False, found.group(0)
        return None, True, found.group(0)

    # Month and year only, like 05/2027 or 2027.05. Packages mean the end of
    # that month, so the last day is used, and the user checks it.
    found = re.search(MONTH_YEAR, text)
    if found:
        month = int(found.group(1))
        year = int(found.group(2))
        if real_date(year, month, 1):
            return last_day_of_month(year, month), True, found.group(0)
    found = re.search(YEAR_MONTH, text)
    if found:
        year = int(found.group(1))
        month = int(found.group(2))
        if real_date(year, month, 1):
            return last_day_of_month(year, month), True, found.group(0)

    # No date that can be trusted.
    return None, False, ""


# -------------------------------------------------------------------
# 3. PARSE A DATE
# -------------------------------------------------------------------
def clean_text(text):
    """Get date text ready to read: capital letters, spaces, no clock times."""
    # Use capital letters, and put a space between digits and letters, so
    # "27may27" reads as "27 MAY 27". (\1 and \2 put back the digit and the
    # letter that were found, with a space between them.)
    text = text.upper()
    text = re.sub(r"(\d)([A-Z])", r"\1 \2", text)
    text = re.sub(r"([A-Z])(\d)", r"\1 \2", text)
    # Clock times like 13:47 are not part of the date. They become a word, so
    # no date shape can take the hour or the minutes as a day, month or year.
    text = re.sub(r"\d{2}:\d{2}", " TIME ", text)
    return text

def parse_date(text):
    """Return (date as YYYY-MM-DD or None, unsure) for the date in the text.

    unsure is True when the date could mean more than one day, when it can't
    be trusted (like 2027.02.30, probably a misread), when the line has two
    dates, or when only the month and year are printed. Then the app asks the
    user to check it.
    """
    # Step 1: Clean up the text (capital letters, spaces, clock times).
    text = clean_text(text)

    # Step 2: Read one date on the line.
    date, unsure, used = read_first_date(text)
    if used == "":
        return None, False

    # Step 3: A line with a second date, like "PRD 16.01.2021 EXP 15.01.2022"
    # or "MFG 10 AUG 2020 EXP 12/2022", doesn't say which one is meant, so the
    # user checks it. The date that was read is taken out, and the rest is read
    # again. Numbers that make no date, like a lot code, don't count, and
    # neither does the same date printed twice.
    rest = text.replace(used, " ", 1)
    second_date, second_unsure, second_used = read_first_date(rest)
    if second_used != "" and (second_date is None or second_date != date):
        return None, True
    return date, unsure


# -------------------------------------------------------------------
# 4. GUESS A DATE
# -------------------------------------------------------------------
def guess_date(text):
    """Pick one likely date from a line that parse_date isn't sure about.

    The scan fills the form with this guess, and the app still asks the user to
    review it. Returns a YYYY-MM-DD date, or None when the line holds no date.
    """
    text = clean_text(text)
    possible = []

    # Step 1: A date with a month name or a month and year (read_first_date).
    date, unsure, used = read_first_date(text)
    if date is not None:
        possible.append(date)

    # Step 2: Every way the three-number dates on the line could be read.
    # A 1-digit day or month gets a 0 in front, so 5/27/2027 reads as 05/27/2027.
    for found in re.finditer(THREE_NUMBERS, text):
        parts = []
        for part in [found.group(1), found.group(2), found.group(3)]:
            if len(part) == 1:
                part = "0" + part
            parts.append(part)
        for year, month, day in readings_of_three_numbers(parts[0], parts[1], parts[2]):
            possible.append(as_text(year, month, day))

    # Step 3: A month and day with no year, like "BEST BY JUN 12", means the next
    # time that day comes: this year if it hasn't passed yet, otherwise next year.
    if len(possible) == 0:
        found = re.search(MONTHNAME_DAY, text)
        if found:
            month = MONTH_NAMES[found.group(1)[:3]]
            day = int(found.group(2))
        else:
            found = re.search(DAY_MONTHNAME, text)
            if found:
                day = int(found.group(1))
                month = MONTH_NAMES[found.group(2)[:3]]
        if found:
            today = datetime.date.today()
            year = today.year
            if real_date(year, month, day) and as_text(year, month, day) < today.isoformat():
                year = year + 1
            if real_date(year, month, day):
                possible.append(as_text(year, month, day))

    if len(possible) == 0:
        return None

    # Step 4: An expiry date is usually still to come, so the soonest date from
    # today on is picked. If every date has passed, the latest one is picked.
    # (Dates written as YYYY-MM-DD text sort in date order.)
    today = datetime.date.today().isoformat()
    coming = []
    for date in possible:
        if date >= today:
            coming.append(date)
    if len(coming) > 0:
        return min(coming)
    return max(possible)
