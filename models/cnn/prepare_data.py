"""
prepare_data.py - first file of the CNN part (PP-03, step 1 of 3), makes the crops for training.

What we do in this file:
  Step 1: settings - folders, file names and sizes.
  Step 2: helpers to open photos, find text boxes, check dates and cut crops (read_date.py use them too).
  Step 3: read the labels and take the first 400 ExpDate training photos.
  Step 4: start the RapidOCR text finder one time.
  Step 5: go through every photo, cut out each text line (128 x 32, grey), give it label 1 (date) or 0.
  Step 6: save all crops to models/cnn/data/crops.npz, train_cnn.py use this file.
  Step 7: print the counts.

Run from the project folder:
    backend/.venv/bin/python models/cnn/prepare_data.py
"""

import json
import math
import os

import numpy as np
from PIL import Image, ImageOps
from rapidocr import RapidOCR

# -------------------------------------------------------------------
# SETTINGS - folders, file names and sizes
# -------------------------------------------------------------------
# Step 1: settings - folders, file names and sizes
CNN_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(CNN_DIR, "data", "Products-Real")
CROPS_FILE = os.path.join(CNN_DIR, "data", "crops.npz")

NUMBER_OF_PHOTOS = 400          # we take first 400 training photos, sorted by name
CROP_WIDTH = 128
CROP_HEIGHT = 32
DATE_CLASSES = ["date", "exp"]  # train photos say "date" for dates, evaluation photos say "exp" and "date"


# -------------------------------------------------------------------
# HELPER FUNCTIONS (read_date.py also use these)
# -------------------------------------------------------------------
# Step 2: helpers to open photos, find text boxes, check dates and cut crops (read_date.py use them too)
# 2.1: read the labels file
def load_labels(folder):
    """Read annotations.json from "train" or "evaluation" folder."""
    path = os.path.join(DATA_DIR, folder, "annotations.json")
    with open(path, encoding="utf-8") as file:
        return json.load(file)


# 2.2: open one photo the right way up
def load_photo(path):
    """Open photo the right way up, as RGB picture."""
    with Image.open(path) as photo:
        # Phones save some photos sideways, with a note (EXIF) that say how to turn it.
        # exif_transpose turn the photo so it match the labels.
        photo = ImageOps.exif_transpose(photo)
        return photo.convert("RGB")


# 2.3: find the text boxes on one photo with RapidOCR
def find_text_boxes(engine, photo):
    """Give back one (x1, y1, x2, y2) box for every text line RapidOCR find."""
    # 2.3.1: ask RapidOCR where the text is. It take the PIL photo as it is and
    # fix the colour order by itself. use_rec=False: only find text, no reading yet.
    # use_cls (the turn step) only matter for reading, so we keep it off.
    result = engine(photo, use_det=True, use_cls=False, use_rec=False)
    if result.boxes is None:
        return []

    # 2.3.2: make each box a plain rectangle inside the photo
    width, height = photo.size
    boxes = []
    for corners in result.boxes:
        # Each box come as 4 corner points. We take smallest and biggest x and y.
        # Left and top we round down, right and bottom round up, so no text get
        # cut off, and we keep the box inside the photo.
        xs = [point[0] for point in corners]
        ys = [point[1] for point in corners]
        x1 = max(0, math.floor(min(xs)))
        y1 = max(0, math.floor(min(ys)))
        x2 = min(width, math.ceil(max(xs)))
        y2 = min(height, math.ceil(max(ys)))
        # Skip box with no width or height left (can happen at photo edge).
        if x2 > x1 and y2 > y1:
            boxes.append((x1, y1, x2, y2))
    return boxes


# 2.4: take the real date boxes from the labels
def date_boxes_from_labels(photo_labels):
    """Give back the real date boxes of one photo, from its labels."""
    date_boxes = []
    for label in photo_labels["ann"]:
        if label["cls"] in DATE_CLASSES:
            date_boxes.append(tuple(label["bbox"]))
    return date_boxes


# 2.5: check if one found box hold one real date
def contains_date(box, date_box):
    """True if centre of the real date box is inside our found box."""
    # RapidOCR box a whole printed line, like "Best Before: 21.01.22", but the
    # label box only the date. So found box count as date when the middle point
    # of the real date box sit inside it.
    x1, y1, x2, y2 = box
    centre_x = (date_box[0] + date_box[2]) / 2
    centre_y = (date_box[1] + date_box[3]) / 2
    return x1 <= centre_x <= x2 and y1 <= centre_y <= y2


# 2.6: check if one found box hold any real date of the photo
def box_has_a_date(box, date_boxes):
    """True if found box hold at least one real date of the photo."""
    for date_box in date_boxes:
        if contains_date(box, date_box):
            return True
    return False


# 2.7: cut one crop out and make it 128 x 32
def cut_crop(gray_photo, box):
    """Cut one box out of grey photo and resize it to 128 x 32 pixels."""
    crop = gray_photo.crop(box)
    crop = crop.resize((CROP_WIDTH, CROP_HEIGHT))
    return np.array(crop, dtype=np.uint8)


# -------------------------------------------------------------------
# CUT AND LABEL THE CROPS
# -------------------------------------------------------------------
if __name__ == "__main__":
    # Step 3: read the labels and take the first 400 ExpDate training photos
    labels = load_labels("train")
    photo_names = sorted(labels.keys())[:NUMBER_OF_PHOTOS]
    print("Photos:", len(photo_names))

    # Step 4: start the RapidOCR text finder one time.
    # Only one time, because start it for every photo is slow.
    # log_level "warning" hide RapidOCR start-up messages.
    engine = RapidOCR(params={"Global.log_level": "warning"})

    # Step 5: go through every photo, cut out each text line (128 x 32, grey), give it label 1 (date) or 0
    crops = []
    crop_labels = []
    photo_numbers = []          # which photo each crop come from (0 to 399)
    photos_without_boxes = 0
    real_dates = 0
    real_dates_in_a_box = 0

    for photo_number, name in enumerate(photo_names):
        # 5.1: open the photo, make a grey copy, take its real dates and find its text boxes
        photo = load_photo(os.path.join(DATA_DIR, "train", "images", name))
        gray_photo = photo.convert("L")
        date_boxes = date_boxes_from_labels(labels[name])
        boxes = find_text_boxes(engine, photo)

        if len(boxes) == 0:
            photos_without_boxes += 1

        # 5.2: cut each box out and give it label 1 (date) or 0 (no date)
        for box in boxes:
            crops.append(cut_crop(gray_photo, box))
            if box_has_a_date(box, date_boxes):
                crop_labels.append(1)
            else:
                crop_labels.append(0)
            photo_numbers.append(photo_number)

        # 5.3: here we count real dates that sit inside at least one found box.
        # If no box hold a date, the CNN can never find it later.
        for date_box in date_boxes:
            real_dates += 1
            for box in boxes:
                if contains_date(box, date_box):
                    real_dates_in_a_box += 1
                    break

        if (photo_number + 1) % 50 == 0:
            print("Done", photo_number + 1, "photos,", len(crops), "crops so far")

    # Step 6: save all crops to models/cnn/data/crops.npz, train_cnn.py use this file.
    # We save as uint8 (0-255), it keep the file small.
    crops = np.array(crops, dtype=np.uint8)
    crop_labels = np.array(crop_labels, dtype=np.uint8)
    photo_numbers = np.array(photo_numbers)
    np.savez(CROPS_FILE, crops=crops, labels=crop_labels, photo_numbers=photo_numbers)

    # Step 7: print the counts
    number_of_dates = int(crop_labels.sum())
    print()
    print("Crops:", len(crops))
    print(f"Date crops: {number_of_dates} ({number_of_dates / len(crops):.2%})")
    print("Not-date crops:", len(crops) - number_of_dates)
    print("Photos with no text found:", photos_without_boxes)
    print(f"Real dates inside a found box: {real_dates_in_a_box} of {real_dates} "
          f"({real_dates_in_a_box / real_dates:.2%})")
    print("Saved to", CROPS_FILE)
