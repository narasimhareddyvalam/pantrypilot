"""
measure_scans.py - we check how good the whole scan works, numbers for the slides (PP-04).

What we do in this file:
  Step 1: settings: where the test lines are and which photo we start from
  Step 2: load photo labels and label type of every test line
  Step 3: for each photo, get real dates printed on it
  Step 4: scan the photo same as POST /scans, and time it
  Step 5: put result in one of five outcomes
  Step 6: check label type when date is right
  Step 7: on photos with two or more dates, check we gave the latest one
  Step 8: print the numbers for the slides

We run read_label from scan.py, same code POST /scans uses, on ExpDate
training photos img_00701.jpg to img_01102.jpg. No model learned from these
photos and no setting was picked with them. For each photo we check:
  - the date: shown as sure and right, shown as sure but wrong, or sent to
    user to check ("Please check this"). Date counts as right when it is
    one of the dates printed on package (some print a production date too).
  - the label type, when date is right (against models/bert/test_lines.csv)
  - on photos that print two or more different dates, did app fill in
    the latest one: expiry date always comes after production date

Run from project folder (needs the ExpDate photos, see the README):
    backend/.venv/bin/python backend/measure_scans.py
"""

import csv
import os
import time

from PIL import Image

from dates import parse_date
from scan import read_label

# scan.py already added models/cnn to Python search path, so we can import prepare_data too.
from prepare_data import DATA_DIR, load_labels

# -------------------------------------------------------------------
# Step 1: settings: where the test lines are and which photo we start from
# -------------------------------------------------------------------
BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
TEST_LINES_FILE = os.path.join(BACKEND_DIR, "..", "models", "bert", "test_lines.csv")
FIRST_PHOTO = 700     # position 700 in the sorted names is img_00701.jpg, as in collect_real_lines.py


# -------------------------------------------------------------------
# MEASURE (steps 2 to 8 run when we start this file)
# -------------------------------------------------------------------
if __name__ == "__main__":
    # Step 2: load photo labels and label type of every test line
    # We look up label type by (photo, printed date).
    labels = load_labels("train")
    photo_names = sorted(labels.keys())[FIRST_PHOTO:]
    label_of = {}
    with open(TEST_LINES_FILE, encoding="utf-8") as file:
        for row in csv.DictReader(file):
            label_of[(row["photo"], row["real_date"])] = row["label"]

    # Counters for all the numbers we print at the end.
    outcomes = {
        "sure, right date": 0,
        "sure, wrong date": 0,
        "check, right date filled in": 0,
        "check, wrong date filled in": 0,
        "check, no date filled in": 0,
    }
    photos_with_two_way_dates = 0
    labels_checked = 0
    labels_right = 0
    photos_with_two_dates = 0     # photos that print two or more different dates
    gave_latest_date = 0
    gave_earlier_date = 0
    seconds = 0.0

    for count, name in enumerate(photo_names, start=1):
        # Step 3: for each photo, get real dates printed on it
        # Real dates are YYYY-MM-DD, with same rules as the app. Printed date that
        # can't be read as one day (can be read two ways, or not a real date) has
        # no one right answer, so right result for it is "check".
        real_dates = {}
        two_way = False
        for label in labels[name]["ann"]:
            if label["cls"] == "date":
                date, unsure = parse_date(label["transcription"])
                if date is not None:
                    real_dates[date] = label["transcription"]
                elif unsure:
                    two_way = True
        if two_way:
            photos_with_two_way_dates += 1

        # Step 4: scan the photo same as POST /scans, and time it
        with Image.open(os.path.join(DATA_DIR, "train", "images", name)) as picture:
            picture.load()
            start = time.time()
            result = read_label(picture)
            seconds += time.time() - start

        # Step 5: put result in one of five outcomes
        # Date shown as sure but wrong is the risky one: nothing asks user to check it.
        right_date = result["date"] is not None and result["date"] in real_dates
        if not result["requiresReview"]:
            if right_date:
                outcomes["sure, right date"] += 1
            else:
                outcomes["sure, wrong date"] += 1
        elif result["date"] is None:
            outcomes["check, no date filled in"] += 1
        elif right_date:
            outcomes["check, right date filled in"] += 1
        else:
            outcomes["check, wrong date filled in"] += 1

        # Step 6: check label type when date is right (against the test line)
        if right_date:
            printed = real_dates[result["date"]]
            if (name, printed) in label_of:
                expected = label_of[(name, printed)]
                if expected == "other":
                    expected = None      # app sends null for "no label word"
                labels_checked += 1
                if result["labelType"] == expected:
                    labels_right += 1

        # Step 7: on photos with two or more dates, check we gave the latest one
        # When photo prints two or more different dates, the one user needs is the
        # latest: expiry date always comes after production date. max() finds it,
        # because YYYY-MM-DD text sorts in date order.
        if len(real_dates) >= 2:
            photos_with_two_dates += 1
            if result["date"] == max(real_dates):
                gave_latest_date += 1
            elif result["date"] in real_dates:
                gave_earlier_date += 1

        if count % 100 == 0:
            print("Done", count, "photos")

    # Step 8: print the numbers for the slides
    total = len(photo_names)
    sure = outcomes["sure, right date"] + outcomes["sure, wrong date"]
    check = total - sure
    right_filled = outcomes["sure, right date"] + outcomes["check, right date filled in"]
    print()
    print(f"Photos: {total} (ExpDate training photos img_00701.jpg to img_01102.jpg)")
    print(f"  with a printed date that can't be read as one day: {photos_with_two_way_dates}")
    print()
    print(f"Shown as sure (no \"Please check this\"):  {sure:3d}  ({sure / total:.2f})")
    print(f"  right date:                            {outcomes['sure, right date']:3d}")
    print(f"  wrong date:                            {outcomes['sure, wrong date']:3d}")
    print(f"Sent to \"Please check this\":             {check:3d}  ({check / total:.2f})")
    print(f"  right date already filled in:          {outcomes['check, right date filled in']:3d}")
    print(f"  wrong date filled in:                  {outcomes['check, wrong date filled in']:3d}")
    print(f"  no date filled in:                     {outcomes['check, no date filled in']:3d}")
    print(f"Right date filled in, sure or not:       {right_filled:3d}  ({right_filled / total:.2f})")
    print()
    if labels_checked > 0:
        print(f"Label type, when the date is right:      {labels_right} of {labels_checked}  ({labels_right / labels_checked:.2f})")
    print(f"Photos with two or more different dates: {photos_with_two_dates:3d}")
    print(f"  latest date filled in:                 {gave_latest_date:3d}")
    print(f"  an earlier date filled in:             {gave_earlier_date:3d}")
    print(f"Time per scan:                           {seconds / total:.2f} s")
