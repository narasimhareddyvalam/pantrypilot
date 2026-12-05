"""
collect_real_lines.py - BERT part step 2 of 4 (PP-04), here we collect real text lines from ExpDate photos.

For every labelled date we read the text line that hold the date (we find it with
the dataset date box, not the CNN) plus the 3 lines nearest to it, joined same way
as the practice lines. We use the PP-03 OCR code for this.

What we do in this file:
  Step 1: settings - output files and where test photos start, and we import the PP-03 scanner code.
  Step 2: collect_lines read the date line and its 3 nearest lines for every labelled date, and save them.
  Step 3: real lines from the 665 evaluation photos. BERT learn from most of them,
          next to the practice lines, and the rest check it during training.
  Step 4: test lines from training photos img_00701.jpg to img_01102.jpg. No model
          learn from them and no setting is picked with them, they only test BERT.
Saves models/bert/data/real_lines_to_label.csv and test_lines_to_label.csv.
The labelled copies we keep in Git as models/bert/real_lines.csv and test_lines.csv.

Run from the project folder:
    backend/.venv/bin/python models/bert/collect_real_lines.py
"""

import csv
import os
import sys

# -------------------------------------------------------------------
# SETTINGS - output files and where test photos start
# -------------------------------------------------------------------
# Step 1: settings - output files and where test photos start, and we import the PP-03 scanner code
# 1.1: output files and where test photos start
BERT_DIR = os.path.dirname(os.path.abspath(__file__))
REAL_FILE = os.path.join(BERT_DIR, "data", "real_lines_to_label.csv")
TEST_FILE = os.path.join(BERT_DIR, "data", "test_lines_to_label.csv")
FIRST_TEST_PHOTO = 700     # position 700 in sorted names (img_00701.jpg) to the end, used only for test

# 1.2: the PP-03 scanner code is in models/cnn. We add that folder to Python search
# path, so this script can import from it.
sys.path.insert(0, os.path.join(BERT_DIR, "..", "cnn"))
from prepare_data import DATA_DIR, contains_date, find_text_boxes, load_labels, load_photo
from read_date import engine, label_text, read_nearby_lines, read_text


# -------------------------------------------------------------------
# COLLECT THE LINES OF SOME PHOTOS
# -------------------------------------------------------------------
# Step 2: collect_lines read the date line and its 3 nearest lines for every labelled date, and save them
def collect_lines(folder, labels, photo_names, output_file):
    """For every labelled date read the date line and its 3 nearest lines, and save them."""
    rows = []
    dates_not_boxed = 0
    for count, name in enumerate(photo_names, start=1):
        photo = load_photo(os.path.join(DATA_DIR, folder, "images", name))
        boxes = find_text_boxes(engine, photo)

        for label in labels[name]["ann"]:
            # "exp" is the expiry date, "date" is any other printed date.
            if label["cls"] not in ["exp", "date"]:
                continue

            # 2.1: find the text line that hold this date
            date_box = None
            for box in boxes:
                if contains_date(box, label["bbox"]):
                    date_box = box
                    break
            if date_box is None:
                dates_not_boxed += 1
                continue

            # 2.2: read the date line and its 3 nearest lines
            date_line = read_text(photo, date_box)
            nearby = read_nearby_lines(photo, boxes, date_box)
            rows.append([len(rows) + 1, name, label["cls"], label["transcription"], label_text(date_line, nearby)])

        if count % 100 == 0:
            print("  done", count, "photos,", len(rows), "lines so far")

    # 2.3: save the lines to CSV, ready for labelling by hand
    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    with open(output_file, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["id", "photo", "date_class", "real_date", "text"])
        writer.writerows(rows)
    print(" ", len(rows), "lines,", dates_not_boxed, "dates no text line holds. Saved to", output_file)


# -------------------------------------------------------------------
# MAIN
# -------------------------------------------------------------------
if __name__ == "__main__":
    # Step 3: real lines from all 665 evaluation photos
    print("Real lines (all 665 evaluation photos):")
    evaluation_labels = load_labels("evaluation")
    collect_lines("evaluation", evaluation_labels, sorted(evaluation_labels.keys()), REAL_FILE)

    # Step 4: test lines from training photos 701 to 1102
    print("Test lines (training photos img_00701.jpg to img_01102.jpg):")
    train_labels = load_labels("train")
    collect_lines("train", train_labels, sorted(train_labels.keys())[FIRST_TEST_PHOTO:], TEST_FILE)
