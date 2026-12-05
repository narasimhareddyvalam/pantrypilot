"""
read_date.py - last file of the CNN part (PP-03, step 3 of 3), here we find and read the date on a photo.

What we do in this file:
  Step 1: settings - model file, date patterns, numbers.
  Step 2: load the CNN and start RapidOCR one time, with a lock so one photo at a time.
  Step 3: the CNN from train_cnn.py give each text line a score: how much it look like the date.
  Step 4: RapidOCR read the text of one line, and of the lines near the date line.
  Step 5: check if a text look like a date.
  Step 6: RapidOCR read the 3 best lines, we keep the ones that look like a date.
  Step 7: if none look like a date, RapidOCR read the whole photo as backup.
  Step 8: find_date_in_photo put it all together: find lines, score them, read them, backup.
  Step 9: find_date read one photo file and give back the best date.
  Step 10: small helpers for the measuring (expiry label, digits, right or wrong).
  Step 11: measure all this on the first 120 test photos (numbers for the slides).
  Step 12: main - read one photo when a path is given, if not, measure the test photos.

The app scan route (POST /scans) use find_date_in_photo(photo). It give back every date line
from Step 6, each one with the 3 lines nearest to it, so BERT (PP-04) can label
each one and the app can pick the expiry date, not a production date.

Run from the project folder.
  Measure it on the first 120 test photos (the numbers for the slides):
    backend/.venv/bin/python models/cnn/read_date.py
  Read one photo:
    backend/.venv/bin/python models/cnn/read_date.py path/to/photo.jpg
"""

import os
import re
import sys
import threading
import time

import numpy as np
import tensorflow as tf
from rapidocr import RapidOCR

from prepare_data import (
    DATA_DIR,
    box_has_a_date,
    contains_date,
    cut_crop,
    date_boxes_from_labels,
    find_text_boxes,
    load_labels,
    load_photo,
)

# -------------------------------------------------------------------
# SETTINGS - model file, date patterns, numbers
# -------------------------------------------------------------------
# Step 1: settings - model file, date patterns, numbers
CNN_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_FILE = os.path.join(CNN_DIR, "date_cnn.keras")

BOXES_TO_READ = 3                       # we read the 3 best boxes
DATE_PATTERN = r"\d{1,4}[./ -]\d{1,4}"  # digits, then . / space or -, then digits
# Month name with a number after it, like 10 AUG 2022, AUG 10 2022 or JAN 2027,
# same month names as backend/dates.py. \b is a word edge, so "MARINATED 2" is
# not March. Number must come after the month, so a line like
# "VITAMIN B6, MAY CONTAIN MILK" is not a date.
MONTH = (r"\b(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|SEPT|OCT|NOV|DEC|JANUARY|FEBRUARY|MARCH|APRIL"
         r"|JUNE|JULY|AUGUST|SEPTEMBER|OCTOBER|NOVEMBER|DECEMBER)\b")
SEP = r"[,./\- ]{1,3}"                  # 1 to 3 of , . / - or space, same as backend/dates.py
MONTH_DATE_PATTERN = MONTH + SEP + r"\d"
NUMBER_OF_TEST_PHOTOS = 120
SCORE_CUTOFF = 0.5                      # box with score 0.5 or more we call "date"

# Step 2: load the CNN and start RapidOCR one time, with a lock so one photo at a time.
# 2.1: load the CNN and start the text finder one time, when this file start.
model = tf.keras.models.load_model(MODEL_FILE)
engine = RapidOCR(params={"Global.log_level": "warning"})

# 2.2: only one photo at a time can go through the engine and the CNN. RapidOCR keep
# the settings of the current call (use_det, use_rec ...) inside the engine, so
# two scans at same time (two phones using the app) would mix them up.
# find_date_in_photo hold this lock while it work.
scanner_lock = threading.Lock()


# -------------------------------------------------------------------
# FIND AND READ THE DATE
# -------------------------------------------------------------------
# Step 3: the CNN from train_cnn.py give each text line a score: how much it look like the date
def score_boxes(photo, boxes):
    """Give every box a CNN score from 0 to 1, 1 mean "this is the date"."""
    # 3.1: cut every box out of the grey photo
    if len(boxes) == 0:
        return []
    gray_photo = photo.convert("L")
    crops = []
    for box in boxes:
        crops.append(cut_crop(gray_photo, box))

    # 3.2: make crops ready same way as train_cnn.py (pixels 0-1, add channel), then CNN score them
    crops = np.array(crops, dtype="float32") / 255.0
    crops = np.expand_dims(crops, -1)
    predictions = model.predict(crops, verbose=0)

    # 3.3: predict give one score per box, each in own list: [[0.91], [0.02], ...]
    # so we take them out into one plain list
    scores = []
    for prediction in predictions:
        scores.append(float(prediction[0]))
    return scores


# Step 4: RapidOCR read the text of one line, and of the lines near the date line
# 4.1: read the text in one box
def read_text(photo, box):
    """Read the text inside one box with RapidOCR (only reading, no finding)."""
    # The turn step (use_cls) stay off, because it turned some correct dates
    # upside down before reading them.
    result = engine(photo.crop(box), use_det=False, use_cls=False, use_rec=True)
    if result.txts:
        return result.txts[0]
    return ""


# 4.2: read the 3 lines nearest to the date line
def read_nearby_lines(photo, boxes, date_box, how_many=3):
    """Read the lines closest to the date line, nearest first (BERT use them in PP-04)."""
    # A label word like "Best before" is often on own line next to the date. In
    # PP-03's 120 test photos it sit on the date line or one of the 3 nearest lines
    # about 9 times in 10 (about 8 in 10 over all ExpDate photos).
    # This use the shared OCR engine, so in the app it must run while
    # scanner_lock is held, like the other engine calls.

    # 4.2.1: find how far each other box is from the date box (centre to centre)
    date_x = (date_box[0] + date_box[2]) / 2
    date_y = (date_box[1] + date_box[3]) / 2
    distances = []
    for box in boxes:
        if box == date_box:
            continue
        box_x = (box[0] + box[2]) / 2
        box_y = (box[1] + box[3]) / 2
        distance = ((box_x - date_x) ** 2 + (box_y - date_y) ** 2) ** 0.5
        distances.append((distance, box))
    distances.sort()

    # 4.2.2: read the nearest few boxes, skip empty ones
    texts = []
    for distance, box in distances[:how_many]:
        text = read_text(photo, box)
        if text != "":
            texts.append(text)
    return texts


# 4.3: join the date line and its nearby lines into one text for BERT
def label_text(date_line, nearby_lines):
    """Join date line and nearby lines same way BERT learned them: "a | b | c"."""
    return " | ".join([date_line] + nearby_lines)


# Step 5: check if a text look like a date
def looks_like_date(text):
    """True if text have a date-like part, like 2025.01.28, 28/01, 21-01-22 or 10 AUG 2022."""
    # 5.1: number dates, like 2025.01.28 or 28/01
    if re.search(DATE_PATTERN, text) is not None:
        return True
    # 5.2: month name with a number after it. First we put a space between
    # digits and letters, so "15JAN27" read as "15 JAN 27", same as backend/dates.py.
    text = text.upper()
    text = re.sub(r"(\d)([A-Z])", r"\1 \2", text)
    text = re.sub(r"([A-Z])(\d)", r"\1 \2", text)
    return re.search(MONTH_DATE_PATTERN, text) is not None


# Step 6: RapidOCR read the 3 best lines, we keep the ones that look like a date
def read_from_boxes(photo, boxes, scores):
    """Read the best boxes, give back every date-like text with its box, best score first."""
    # 6.1: put each score with its box, then sort so highest score come first
    pairs = []
    for i in range(len(boxes)):
        pairs.append((scores[i], boxes[i]))
    pairs.sort(reverse=True)

    # 6.2: read all 3 best boxes and keep the date-like ones. A package can print
    # more than one date (like production date and expiry date), so we don't stop at first date.
    found = []
    for score, box in pairs[:BOXES_TO_READ]:
        text = read_text(photo, box)
        if looks_like_date(text):
            found.append((text, box))
    return found


# Step 7: if none look like a date, RapidOCR read the whole photo as backup
def read_whole_photo(photo):
    """Backup plan: read every line on photo, give back the date-like ones in reading order."""
    # 7.1: find and read in one call. Turn step stay off, same as read_text.
    result = engine(photo, use_det=True, use_cls=False, use_rec=True)
    # 7.2: keep only the lines that look like a date
    found = []
    if result.txts:
        for text in result.txts:
            if looks_like_date(text):
                found.append(text)
    return found


# Step 8: find_date_in_photo put it all together: find lines, score them, read them, backup
def find_date_in_photo(photo):
    """Find and read the date lines on an open photo, and the lines near each one.

    Give back (date_lines, how). date_lines is a list of (text, nearby_lines),
    best CNN score first: every date-like line from the 3 best lines, each with
    the 3 lines nearest to it, for BERT. how is "box", "whole photo" or
    "not found". Whole-photo backup give its date-like lines in reading order,
    with no nearby lines.
    """
    with scanner_lock:
        # 8.1: find every text line
        boxes = find_text_boxes(engine, photo)

        # 8.2: give every line a CNN score
        scores = score_boxes(photo, boxes)

        # 8.3: read best 3 lines and keep the date-like ones, each with its 3 nearest lines
        date_lines = []
        for text, box in read_from_boxes(photo, boxes, scores):
            date_lines.append((text, read_nearby_lines(photo, boxes, box)))
        if len(date_lines) > 0:
            return date_lines, "box"

        # 8.4: backup plan, read the whole photo (date_lines is still empty here)
        for text in read_whole_photo(photo):
            date_lines.append((text, []))
        if len(date_lines) > 0:
            return date_lines, "whole photo"
        return [], "not found"


# Step 9: find_date read one photo file and give back the best date
def find_date(photo_path):
    """Find and read the date on one photo file.

    Give back (text, how), same as find_date_in_photo, with the first date line
    found: the best one when how is "box", and "" when nothing found.
    """
    # 9.1: open the photo and run the scanner on it
    date_lines, how = find_date_in_photo(load_photo(photo_path))
    # 9.2: give back only the first date text, or "" if no date
    if len(date_lines) == 0:
        return "", how
    return date_lines[0][0], how


# -------------------------------------------------------------------
# MEASURE ON THE TEST PHOTOS
# -------------------------------------------------------------------
# Step 10: small helpers for the measuring (expiry label, digits, right or wrong)
# 10.1: find the real expiry date of a photo
def expiry_label(photo_labels):
    """Give back box and text of the photo expiry date (its "exp" label)."""
    for label in photo_labels["ann"]:
        if label["cls"] == "exp":
            return tuple(label["bbox"]), label["transcription"]
    return None, ""


# 10.2: keep only the digits of a text
def digits_of(text):
    """Keep only digits 0-9: "2025.01.28" become "20250128"."""
    digits = ""
    for character in text:
        if character in "0123456789":
            digits += character
    return digits


# 10.3: check if what we read is the real expiry date
def read_is_right(text, real_text):
    """True if real date digits show up in the digits we read."""
    real_digits = digits_of(real_text)
    return real_digits != "" and real_digits in digits_of(text)


# Step 11: measure all this on the first 120 test photos (numbers for the slides)
def measure_on_test_photos():
    """Run the scanner on first 120 test photos and print the numbers for the slides."""
    # 11.1: read the labels, take first 120 test photos, start all counters at 0
    labels = load_labels("evaluation")
    photo_names = sorted(labels.keys())[:NUMBER_OF_TEST_PHOTOS]

    top_box_right = 0
    true_positives = 0       # score 0.5 or more, and hold a date
    false_positives = 0      # score 0.5 or more, but hold no date
    false_negatives = 0      # hold a date, but score below 0.5
    box_reads_right = 0
    whole_photo_reads_right = 0
    scanner_reads_right = 0
    found_by = {"box": 0, "whole photo": 0, "not found": 0}
    box_seconds = 0.0
    whole_photo_seconds = 0.0

    # 11.2: go through each test photo
    for count, name in enumerate(photo_names, start=1):
        photo = load_photo(os.path.join(DATA_DIR, "evaluation", "images", name))
        expiry_box, expiry_text = expiry_label(labels[name])
        date_boxes = date_boxes_from_labels(labels[name])

        # 11.2.1: box reading (find boxes, score them, read best 3), with time
        start = time.time()
        boxes = find_text_boxes(engine, photo)
        scores = score_boxes(photo, boxes)
        found = read_from_boxes(photo, boxes, scores)
        box_text = ""
        if len(found) > 0:
            box_text = found[0][0]    # the best date line (we don't need its box here)
        box_seconds += time.time() - start

        # 11.2.2: whole-photo reading of same photo, with time, to compare
        start = time.time()
        found_lines = read_whole_photo(photo)
        whole_photo_text = ""
        if len(found_lines) > 0:
            whole_photo_text = found_lines[0]    # first date-like line, in reading order
        whole_photo_seconds += time.time() - start

        # 11.2.3: check if the highest score box hold the expiry date
        if len(boxes) > 0:
            best = 0
            for i in range(len(boxes)):
                if scores[i] > scores[best]:
                    best = i
            if contains_date(boxes[best], expiry_box):
                top_box_right += 1

        # 11.2.4: count right and wrong "date" calls at the 0.5 cut-off.
        # Box hold a date when any real date centre is inside it (expiry or
        # other date), same rule the CNN was trained with.
        for i in range(len(boxes)):
            holds_date = box_has_a_date(boxes[i], date_boxes)
            called_date = scores[i] >= SCORE_CUTOFF
            if called_date and holds_date:
                true_positives += 1
            elif called_date and not holds_date:
                false_positives += 1
            elif holds_date and not called_date:
                false_negatives += 1

        # 11.2.5: check the reads against the real expiry date
        if read_is_right(box_text, expiry_text):
            box_reads_right += 1
        if read_is_right(whole_photo_text, expiry_text):
            whole_photo_reads_right += 1

        # Full scanner make same choice as find_date_in_photo:
        # box reading first, whole photo as the backup.
        if box_text != "":
            scanner_text = box_text
            found_by["box"] += 1
        elif whole_photo_text != "":
            scanner_text = whole_photo_text
            found_by["whole photo"] += 1
        else:
            scanner_text = ""
            found_by["not found"] += 1
        if read_is_right(scanner_text, expiry_text):
            scanner_reads_right += 1

        if count % 20 == 0:
            print("Done", count, "photos")

    # 11.3: work out precision and recall
    number_of_photos = len(photo_names)
    if true_positives + false_positives > 0:
        precision = true_positives / (true_positives + false_positives)
    else:
        precision = 0.0
    if true_positives + false_negatives > 0:
        recall = true_positives / (true_positives + false_negatives)
    else:
        recall = 0.0

    # 11.4: print the numbers for the slides
    print()
    print(f"Test photos: {number_of_photos} (ExpDate evaluation set, first {number_of_photos} by name)")
    print()
    print("Finding the date (a box is right when the real date's centre is inside it):")
    print(f"  top box holds the expiry date:  {top_box_right / number_of_photos:.2f}")
    print(f"  boxes scoring 0.5 or more:      precision {precision:.2f}, recall {recall:.2f}")
    print()
    print("Reading the expiry date (right when its digits appear in the text read):")
    print(f"  box reading (best 3 boxes):     {box_reads_right / number_of_photos:.2f}"
          f"  ({box_seconds / number_of_photos:.2f} s per photo)")
    print(f"  whole-photo reading:            {whole_photo_reads_right / number_of_photos:.2f}"
          f"  ({whole_photo_seconds / number_of_photos:.2f} s per photo)")
    print(f"  full scanner (box, then whole): {scanner_reads_right / number_of_photos:.2f}")
    print(f"  found by: box {found_by['box']}, whole photo {found_by['whole photo']}, "
          f"not found {found_by['not found']}")


# -------------------------------------------------------------------
# MAIN
# -------------------------------------------------------------------
if __name__ == "__main__":
    # Step 12: main - read one photo when a path is given, if not, measure the test photos
    # 12.1: some terminals can't show Chinese or Korean letters, OCR text can
    # have them. errors="replace" print a ? for those, so it don't stop.
    sys.stdout.reconfigure(errors="replace")

    # 12.2: photo path given, so we read just that photo; no path, we measure the test photos
    if len(sys.argv) > 1:
        text, how = find_date(sys.argv[1])
        if how == "not found":
            print("No date found.")
        else:
            print("Date:", text, "| found by:", how)
    else:
        measure_on_test_photos()
