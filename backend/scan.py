"""scan.py - POST /scans, here we read the date label from photo of a food package.

What we do in this file:
  Step 1: settings: folders, models, label types and photo limits
  Step 2: open the photo from phone and check it is ok (read_photo)
  Step 3: give a shared example if page asks for one (load_sample)
  Step 4: if photo has many date lines, pick the date user needs (choose_date_line)
  Step 5: read date and label type from the photo (read_label)
  Step 6: the POST /scans route that puts it all together (scan_photo)

Scanner finds printed date on the photo (PP-03), BERT says the label type from
text around it (PP-04), and simple rules turn date into YYYY-MM-DD (dates.py).
Anything unsure comes back with requiresReview = true, so page asks user to check it.
With ?sample=readable, ambiguous or unreadable, we send one of the shared examples
in shared/fixtures instead, so we can test the review screen.
"""

import json
import os
import sys

from flask import Blueprint, jsonify, request
from PIL import Image, ImageOps, UnidentifiedImageError

from dates import guess_date, parse_date
from errors import PantryError

# Step 1: settings: folders, models, label types and photo limits

# 1.1: shared examples live in shared/fixtures, one folder up from backend/.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FIXTURES_DIR = os.path.join(BASE_DIR, "..", "shared", "fixtures")

# 1.2: scanner code and models live in models/cnn (PP-03) and models/bert (PP-04).
# We add those folders to Python search path so this file can import them.
# Import loads the models one time, when app starts (few seconds).
sys.path.insert(0, os.path.join(BASE_DIR, "..", "models", "cnn"))
sys.path.insert(0, os.path.join(BASE_DIR, "..", "models", "bert"))
from label_type import find_label_type
from read_date import find_date_in_photo, label_text

# 1.3: example names page can ask for, and file each one comes from.
SAMPLE_FILES = {
    "readable": "scan_readable.json",
    "ambiguous": "scan_ambiguous.json",
    "unreadable": "scan_unreadable.json",
}

# 1.4: label types the team agreed on in the design.
LABEL_TYPES = ["expiration", "best_before", "sell_by", "manufacturing", "other"]

# 1.5: label types of dates that look ahead (use by, best before, sell by),
# not like production date, which looks back. When scanner finds more than
# one date line, we fill in a date with one of these labels first.
EXPIRY_TYPES = ["expiration", "best_before", "sell_by"]

# 1.6: biggest photo. Phone photos are about 12 to 50 megapixels. Bigger picture can use too much
# memory to open, so anything over this many pixels we refuse.
MAX_PIXELS = 50_000_000

# 1.7: photo types. Page always sends JPEG, and error message says JPG or PNG, so we allow these two.
PHOTO_FORMATS = ["JPEG", "PNG"]

# 1.8: when BERT is less sure than this about label type, user checks it.
# On the 148 validation lines, BERT was under 0.7 sure on 9 lines and right on
# only 3 of them; on other 139 lines it was right 130 times (0.94).
SURE_ENOUGH = 0.7

# 1.9: long thin picture (like long screenshot) gets blown up to many millions of
# pixels by the text finder, so picture longer than 4 times its width (or
# wider than 4 times its height) we refuse. Phone photos are about 2 to 1.
MAX_SIDE_RATIO = 4

# 1.10: the blueprint that app.py adds to the app
scan_blueprint = Blueprint("scan", __name__)


# Step 2: open the photo from phone and check it is ok (read_photo)
def read_photo(file):
    """Open file from phone as picture, or send polite error."""
    # 2.1: check photo was really sent
    if file is None or file.filename == "":
        raise PantryError("Please add a photo of the package.")

    # 2.2: open file as picture. Phone can send any kind of file,
    # so if Pillow can't open it as JPEG or PNG, it is not a photo we can use.
    try:
        picture = Image.open(file.stream, formats=PHOTO_FORMATS)

        # 2.3: open only reads picture size, not the picture itself.
        # So we check size first, before whole picture goes into memory.
        # Too many pixels or too long and thin, we refuse it.
        width, height = picture.size
        if width * height > MAX_PIXELS:
            raise PantryError("That photo is too big to read. Please use a smaller photo.", 413, "too_large")
        if width > MAX_SIDE_RATIO * height or height > MAX_SIDE_RATIO * width:
            raise PantryError("Please use a regular photo of the label.")
        picture.load()
    except Image.DecompressionBombError:
        # Picture with huge number of pixels can use up all the memory.
        raise PantryError("That photo is too big to read. Please use a smaller photo.", 413, "too_large")
    except (UnidentifiedImageError, OSError):
        raise PantryError("That file isn't a photo we can read. Please use a JPG or PNG photo.")
    return picture


# Step 3: give a shared example if page asks for one (load_sample)
def load_sample(name):
    """Read one shared scan example from shared/fixtures."""
    # 3.1: name must be one we know
    if name not in SAMPLE_FILES:
        raise PantryError("Sample must be readable, ambiguous or unreadable.")
    # 3.2: open its JSON file and give it back
    path = os.path.join(FIXTURES_DIR, SAMPLE_FILES[name])
    with open(path) as sample_file:
        return json.load(sample_file)


# Step 4: if photo has many date lines, pick the date user needs (choose_date_line)
def choose_date_line(date_lines):
    """Pick the date user needs when scanner finds more than one date line."""
    # What comes in: date_lines is list of (date_line, nearby_lines), best CNN score
    # first, or in reading order for the whole-photo backup.
    # What goes out: (date_line, label_type, sure, clear) = chosen line, its label type
    # from BERT, how sure BERT is (0 to 1), and clear. clear is False when photo shows
    # different dates and label words don't say which one to use.

    # 4.1: keep lines that have a date, each with its date and its label type
    # from BERT. Price like "45.00" or barcode can look like date to the scanner,
    # but has none. Unsure date (like 03/04/27, or the misread 2021.10.2077) we keep
    # with date None, because it can still be the expiry date.
    kept = []
    for date_line, nearby_lines in date_lines:
        date, unsure = parse_date(date_line)
        if date is not None or unsure:
            label_type, sure = find_label_type(label_text(date_line, nearby_lines))
            kept.append((date_line, date, label_type, sure))

    # 4.2: no line has a date, so we still use first line, so user sees what was read.
    if len(kept) == 0:
        date_line, nearby_lines = date_lines[0]
        label_type, sure = find_label_type(label_text(date_line, nearby_lines))
        return date_line, label_type, sure, True

    # 4.3: lines with expiry-type label go first, like "EXP" over "MFG".
    # Only when there are none, all lines take part.
    choices = []
    for date_line, date, label_type, sure in kept:
        if label_type in EXPIRY_TYPES:
            choices.append((date_line, date, label_type, sure))
    if len(choices) == 0:
        choices = kept

    # 4.4: from the choices, latest date wins, because expiry date always
    # comes after production date. YYYY-MM-DD text sorts in date order, so ">"
    # finds the later one. If no choice has a date, we use first one.
    chosen = choices[0]
    for date_line, date, label_type, sure in choices:
        chosen_date = chosen[1]
        if date is not None and (chosen_date is None or date > chosen_date):
            chosen = (date_line, date, label_type, sure)
    chosen_line, chosen_date, chosen_label, chosen_sure = chosen

    # 4.5: choice is clear when every other line has same date, or when
    # chosen date has expiry label and other lines are production dates.
    # If not, user checks it.
    clear = True
    for date_line, date, label_type, sure in kept:
        if date_line == chosen_line:
            continue
        same_date = date is not None and date == chosen_date
        production_beside_expiry = chosen_label in EXPIRY_TYPES and label_type == "manufacturing"
        if not same_date and not production_beside_expiry:
            clear = False

    return chosen_line, chosen_label, chosen_sure, clear


# Step 5: read date and label type from the photo (read_label)
def read_label(picture):
    """Read date and its label type from photo, give back the agreed answer shape."""
    # 5.1: turn photo right way up, in RGB colours, like the training photos
    photo = ImageOps.exif_transpose(picture).convert("RGB")

    # 5.2: find date lines and lines near each one. Nothing found, we send empty answer.
    date_lines, how = find_date_in_photo(photo)
    if how == "not found":
        return {"rawText": "", "labelType": None, "date": None, "requiresReview": True}

    # 5.3: BERT says label type of each date line, and we pick expiry
    # date over production date (see choose_date_line).
    date_line, label_type, sure, clear = choose_date_line(date_lines)

    # 5.4: no label word with the date (BERT says "other"), so form still
    # gets a label: "Use by / Expires", safest guess, because it treats the
    # date as last day to use the food. User checks it before saving.
    label_guessed = False
    if label_type == "other":
        label_type = "expiration"
        label_guessed = True

    # 5.5: turn date text into YYYY-MM-DD. It is unsure when it can
    # mean more than one day, or when only month and year are printed.
    date, unsure = parse_date(date_line)

    # 5.6: ask user to check when anything is not sure: no date, date that
    # can mean more than one day, date found only by whole-photo backup, label
    # type BERT is not sure about, different dates the label words don't settle,
    # or label type we guessed.
    requires_review = (
        date is None
        or unsure
        or how == "whole photo"
        or sure < SURE_ENOUGH
        or not clear
        or label_guessed
    )

    # 5.7: if date text can mean more than one day, form still gets the
    # most likely date, so user only has to check it, not type it.
    if date is None:
        date = guess_date(date_line)
    return {"rawText": date_line, "labelType": label_type, "date": date, "requiresReview": requires_review}


# Step 6: the POST /scans route that puts it all together (scan_photo)
@scan_blueprint.post("/scans")
def scan_photo():
    """Read date label from photo phone sent, or give a shared example."""
    # 6.1: check photo first, so bad photo is refused even when page asks for sample
    picture = read_photo(request.files.get("image"))

    # 6.2: ?sample=readable, ambiguous or unreadable gives one of the
    # shared examples, so we can test review screen
    sample_name = request.args.get("sample")
    if sample_name is not None:
        return jsonify(load_sample(sample_name))

    # 6.3: if no sample, we read the real photo
    return jsonify(read_label(picture))
