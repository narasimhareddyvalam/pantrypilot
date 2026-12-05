"""dates.py - we turn date text read from a package into a YYYY-MM-DD date.

What we do in this file:
  Step 1: settings: month names and the date shapes we look for
  Step 2: small helpers (full year, is it real date, write as text, read three numbers)
  Step 3: read one date from the text (read_first_date)
  Step 4: clean the text and read the date, say if it is unsure (clean_text, parse_date)
  Step 5: guess most likely date when we are not sure (guess_date)

Printed dates come in many orders: 2025.01.28, 28.01.25, 01/28/25, MAY 27 2027.
When text can be read as more than one real date (21.01.22 can be 22 Jan 2021
or 21 Jan 2022), date is "unsure" and app asks user to check it, we don't guess.
Numbers with 1-digit day or month (5/27/2027) we also don't trust, because OCR
often drops a digit; user types them in.
"""

import calendar
import datetime
import re

# -------------------------------------------------------------------
# Step 1: settings: month names and the date shapes we look for
# -------------------------------------------------------------------
# 1.1: month names and their numbers
MONTH_NAMES = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
               "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
# 1.2: whole month name, short or long. \b is word edge, so "MARINATED" is not March.
MONTH = (r"\b(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|SEPT|OCT|NOV|DEC|JANUARY|FEBRUARY|MARCH|APRIL"
         r"|JUNE|JULY|AUGUST|SEPTEMBER|OCTOBER|NOVEMBER|DECEMBER)\b")
# 1.3: what can sit between the parts of a date
SEP = r"[,./\- ]{1,3}"   # 1 to 3 of , . / - or space between the parts of a date

# 1.4: the date shapes, we try them in this order. ( ) marks the parts we keep.
# In month-name shapes, \b keeps each number whole. Number shapes leave
# \b out, because OCR often glues other characters (like Chinese) to the
# digits; readings_of_three_numbers checks how many digits each part has instead.
DAY_MONTHNAME_YEAR = r"\b(\d{1,2})" + SEP + MONTH + SEP + r"(\d{2,4})\b"     # 27 MAY 2027, 27MAY27
MONTHNAME_DAY_YEAR = MONTH + SEP + r"(\d{1,2})" + SEP + r"(\d{2,4})\b"       # MAY 27 2027, MAY 27, 27
MONTHNAME_YEAR = MONTH + SEP + r"(\d{4})\b"                                 # MAY 2027
THREE_NUMBERS = r"(\d{1,4})" + SEP + r"(\d{1,2})" + SEP + r"(\d{1,4})"     # 2025.01.28, 28/01/25, 22 /09 /2021
MONTH_YEAR = r"(\d{1,2})" + SEP + r"(\d{4})"                              # 05/2027
YEAR_MONTH = r"(\d{4})" + SEP + r"(\d{1,2})"                              # 2027.05
# 1.5: month and day with no year, like JUN 12 or 12 JUN. Only guess_date use these.
MONTHNAME_DAY = MONTH + SEP + r"(\d{1,2})\b"                               # JUN 12
DAY_MONTHNAME = r"\b(\d{1,2})" + SEP + MONTH                                # 12 JUN


# -------------------------------------------------------------------
# Step 2: small helpers (full year, is it real date, write as text, read three numbers)
# -------------------------------------------------------------------
# 2.1: full year
def full_year(year_text):
    """Turn "27" or "2027" into 2027."""
    year = int(year_text)
    if year < 100:
        year = 2000 + year
    return year


# 2.2: is it real date
def real_date(year, month, day):
    """Check date is real date: True if day is there in that month (2027-02-30 is not)."""
    # 2.2.1: year must be 2000 to 2099, month 1 to 12, day 1 or more
    if year < 2000 or year > 2099 or month < 1 or month > 12 or day < 1:
        return False
    # 2.2.2: day can't be more than days in that month.
    # monthrange gives (first weekday, number of days), so [1] is number of days.
    return day <= calendar.monthrange(year, month)[1]


# 2.3: write as text
def as_text(year, month, day):
    """Write date as YYYY-MM-DD text."""
    return f"{year:04d}-{month:02d}-{day:02d}"


# 2.4: last day of a month
def last_day_of_month(year, month):
    """Give last day of a month, for dates printed with month and year only."""
    return as_text(year, month, calendar.monthrange(year, month)[1])


# 2.5: read three numbers
def readings_of_three_numbers(first, middle, last):
    """List every real date that three printed numbers can mean."""
    # 2.5.1: printed day, month or short year has 2 digits, long year has 4. Part
    # with 1 or 3 digits is most likely OCR slip (lost or extra digit, like
    # 2022.05.3 for 2022.05.31), so we trust no reading.
    for part in [first, middle, last]:
        if len(part) != 2 and len(part) != 4:
            return []

    # 2.5.2: make every way to read them, by where the 4-digit or 2-digit year is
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

    # 2.5.3: keep only real dates, and each one only one time
    real = []
    for year, month, day in readings:
        if real_date(year, month, day) and (year, month, day) not in real:
            real.append((year, month, day))
    return real


# -------------------------------------------------------------------
# Step 3: read one date from the text (read_first_date)
# -------------------------------------------------------------------
def read_first_date(text):
    """Read one date in the text (text is already capital letters, see parse_date)."""
    # We try date shapes in fixed order: month names first, then numbers.
    # Gives back (date as YYYY-MM-DD or None, unsure, used). used is the part of
    # text we read as date, or "" when text has no date.

    # 3.1: dates with month name are never mixed up: 27 MAY 2027, MAY 27 2027.
    # group(1) is first ( ) from the left, group(2) the second, and so on;
    # the ( ) around month names in MONTH counts too.
    # [:3] keeps first 3 letters, so we look up "SEPTEMBER" as "SEP".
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
    # Month name and year only (MAY 2027): we use last day of month, and it is unsure.
    found = re.search(MONTHNAME_YEAR, text)
    if found:
        month = MONTH_NAMES[found.group(1)[:3]]
        year = int(found.group(2))
        if real_date(year, month, 1):
            return last_day_of_month(year, month), True, found.group(0)

    # 3.2: three numbers, like 2025.01.28 or 21.01.22. If numbers can mean more
    # than one real date, or no date we can trust (like 2027.02.30 or
    # 2021.10.2077, probably misreads), date is unsure and user checks it.
    found = re.search(THREE_NUMBERS, text)
    if found:
        readings = readings_of_three_numbers(found.group(1), found.group(2), found.group(3))
        if len(readings) == 1:
            year, month, day = readings[0]
            return as_text(year, month, day), False, found.group(0)
        return None, True, found.group(0)

    # 3.3: month and year only, like 05/2027 or 2027.05. Packages mean end of
    # that month, so we use last day, and user checks it.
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

    # 3.4: no date we can trust
    return None, False, ""


# -------------------------------------------------------------------
# Step 4: clean the text and read the date, say if it is unsure (clean_text, parse_date)
# -------------------------------------------------------------------
# 4.1: clean the text
def clean_text(text):
    """Make date text ready to read: capital letters, spaces, no clock times."""
    # 4.1.1: use capital letters, and put space between digits and letters, so
    # "27may27" reads as "27 MAY 27". (\1 and \2 put back the digit and the
    # letter we found, with space between them.)
    text = text.upper()
    text = re.sub(r"(\d)([A-Z])", r"\1 \2", text)
    text = re.sub(r"([A-Z])(\d)", r"\1 \2", text)
    # 4.1.2: clock times like 13:47 are not part of date. We make them a word, so
    # no date shape can take hour or minutes as day, month or year.
    text = re.sub(r"\d{2}:\d{2}", " TIME ", text)
    return text

# 4.2: read the date and say if it is unsure
def parse_date(text):
    """Read date in the text, give back (date as YYYY-MM-DD or None, unsure)."""
    # unsure is True when date can mean more than one day, when we can't trust it
    # (like 2027.02.30, probably misread), when line has two dates, or when only
    # month and year are printed. Then app asks user to check it.

    # 4.2.1: clean up the text (capital letters, spaces, clock times)
    text = clean_text(text)

    # 4.2.2: read one date on the line. No date, we give back None.
    date, unsure, used = read_first_date(text)
    if used == "":
        return None, False

    # 4.2.3: line with second date, like "PRD 16.01.2021 EXP 15.01.2022"
    # or "MFG 10 AUG 2020 EXP 12/2022", doesn't say which one is meant, so
    # user checks it. We take out the date we read, and read the rest again.
    # Numbers that make no date, like lot code, don't count, and same date
    # printed two times also doesn't count.
    rest = text.replace(used, " ", 1)
    second_date, second_unsure, second_used = read_first_date(rest)
    if second_used != "" and (second_date is None or second_date != date):
        return None, True
    return date, unsure


# -------------------------------------------------------------------
# Step 5: guess most likely date when we are not sure (guess_date)
# -------------------------------------------------------------------
def guess_date(text):
    """Pick one likely date from a line that parse_date is not sure about."""
    # Scan fills the form with this guess, and app still asks user to check it.
    # Gives back YYYY-MM-DD date, or None when line has no date.
    text = clean_text(text)
    possible = []

    # 5.1: date with month name, or month and year (read_first_date)
    date, unsure, used = read_first_date(text)
    if date is not None:
        possible.append(date)

    # 5.2: every way three-number dates on the line can be read.
    # 1-digit day or month gets a 0 in front, so 5/27/2027 reads as 05/27/2027.
    for found in re.finditer(THREE_NUMBERS, text):
        parts = []
        for part in [found.group(1), found.group(2), found.group(3)]:
            if len(part) == 1:
                part = "0" + part
            parts.append(part)
        for year, month, day in readings_of_three_numbers(parts[0], parts[1], parts[2]):
            possible.append(as_text(year, month, day))

    # 5.3: month and day with no year, like "BEST BY JUN 12", means next
    # time that day comes: this year if not passed yet, if passed then next year.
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

    # 5.4: expiry date is usually still coming, so we pick soonest date from
    # today on. If every date has passed, we pick the latest one.
    # (YYYY-MM-DD text sorts in date order.)
    today = datetime.date.today().isoformat()
    coming = []
    for date in possible:
        if date >= today:
            coming.append(date)
    if len(coming) > 0:
        return min(coming)
    return max(possible)
