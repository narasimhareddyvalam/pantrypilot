"""
make_crops.py - we cut real date boxes out of ExpDate photos (PP-16, part 1 of 2).

We save each date box as 128 x 32 grayscale PNG, same size the scanner CNN use.
The VAE (PP-17) learn from the training crops, and the evaluation crops are the
real crops we compare the VAE and the GAN with.

What we do in this file:
  Step 1: settings - where we save crops, and which training photos we can use
  Step 2: helper functions - skip bad boxes, cut and save the crops
  Step 3: make the training crops, then make the evaluation crops

Run from the project folder:
    backend/.venv/bin/python models/vae/make_crops.py
"""

import os
import sys

from PIL import Image

# Helper functions are in models/cnn folder, so we add that folder to Python search path.
VAE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(VAE_DIR, "..", "cnn"))
from prepare_data import DATA_DIR, cut_crop, date_boxes_from_labels, load_labels, load_photo

# -------------------------------------------------------------------
# Step 1: settings - where we save crops, and which training photos we can use
# -------------------------------------------------------------------
# 1.1: the 2 folders we save crops in
TRAIN_CROPS_DIR = os.path.join(VAE_DIR, "data", "crops", "train")
EVALUATION_CROPS_DIR = os.path.join(VAE_DIR, "data", "crops", "real_evaluation")

# 1.2: training photos the VAE can learn from, by place in sorted names
# (place 0 is img_00001.jpg). Places 340-399 are photos we checked the CNN on,
# and 700-1101 are photos no model learned from, so we leave both out.
TRAIN_PLACES = list(range(0, 340)) + list(range(400, 700))


# -------------------------------------------------------------------
# Step 2: helper functions - skip bad boxes, cut and save the crops
# -------------------------------------------------------------------
# 2.1: skip sideways or too small boxes
def keep_box(box):
    """Say False for sideways date (taller than wide) or box too small to read, True for good box."""
    width = box[2] - box[0]
    height = box[3] - box[1]
    if width < 2 or height < 2:
        return False
    if height > width:
        return False
    return True


# 2.2: cut and save the crops of the chosen photos
def make_crops(folder, places, crops_dir):
    """Cut date boxes of the chosen photos and save each one as PNG."""
    # 2.2.1: we read the labels and sort the photo names.
    labels = load_labels(folder)
    names = sorted(labels.keys())

    # 2.2.2: we start with empty folder, so old crops from earlier run don't stay.
    os.makedirs(crops_dir, exist_ok=True)
    for old_file in os.listdir(crops_dir):
        if old_file.endswith(".png"):
            os.remove(os.path.join(crops_dir, old_file))

    # 2.2.3: we go through every chosen photo, make it gray, and cut every good date box.
    saved = 0
    skipped = 0
    for place in places:
        name = names[place]
        photo = load_photo(os.path.join(DATA_DIR, folder, "images", name))
        gray_photo = photo.convert("L")
        boxes = date_boxes_from_labels(labels[name])
        for number, box in enumerate(boxes):
            if not keep_box(box):
                skipped = skipped + 1
                continue
            crop = cut_crop(gray_photo, box)
            file_name = os.path.splitext(name)[0] + "_" + str(number) + ".png"
            Image.fromarray(crop).save(os.path.join(crops_dir, file_name))
            saved = saved + 1

    # 2.2.4: we print how many crops we saved and how many boxes we skipped.
    print(folder + ": " + str(len(places)) + " photos, " + str(saved) + " crops saved, "
          + str(skipped) + " boxes skipped (sideways or too small)")
    print("  saved to " + crops_dir)


# -------------------------------------------------------------------
# Step 3: make the training crops, then make the evaluation crops
# -------------------------------------------------------------------
if __name__ == "__main__":
    # 3.1: we make the training crops, the VAE learn from these.
    make_crops("train", TRAIN_PLACES, TRAIN_CROPS_DIR)

    # 3.2: we make the real crops to compare with, from every evaluation photo.
    evaluation_count = len(load_labels("evaluation"))
    make_crops("evaluation", list(range(evaluation_count)), EVALUATION_CROPS_DIR)
