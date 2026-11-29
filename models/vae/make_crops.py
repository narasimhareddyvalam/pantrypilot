"""
make_crops.py - PP-16, step 1 of 2.

Cuts the real date boxes out of the ExpDate photos as 128 x 32 grayscale PNGs,
the same size the scanner's CNN uses. The VAE (PP-17) trains on the training
crops, and the evaluation crops are the real crops the VAE and the GAN are
compared with.

Run from the project folder:
    backend/.venv/bin/python models/vae/make_crops.py
"""

import os
import sys

from PIL import Image

# The helpers live in models/cnn, so that folder is added to Python's search path.
VAE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(VAE_DIR, "..", "cnn"))
from prepare_data import DATA_DIR, cut_crop, date_boxes_from_labels, load_labels, load_photo

# -------------------------------------------------------------------
# SETTINGS
# -------------------------------------------------------------------
TRAIN_CROPS_DIR = os.path.join(VAE_DIR, "data", "crops", "train")
EVALUATION_CROPS_DIR = os.path.join(VAE_DIR, "data", "crops", "real_evaluation")

# Training photos the VAE may learn from, by place in the sorted names
# (place 0 is img_00001.jpg). Places 340-399 are the photos the CNN was
# checked on, and 700-1101 are the photos no model learned from, so both
# are left out.
TRAIN_PLACES = list(range(0, 340)) + list(range(400, 700))


# -------------------------------------------------------------------
# 1. HELPER FUNCTIONS
# -------------------------------------------------------------------
def keep_box(box):
    """Skip sideways dates (taller than wide) and boxes too small to read."""
    width = box[2] - box[0]
    height = box[3] - box[1]
    if width < 2 or height < 2:
        return False
    if height > width:
        return False
    return True


def make_crops(folder, places, crops_dir):
    """Cut the date boxes of the chosen photos and save each one as a PNG."""
    labels = load_labels(folder)
    names = sorted(labels.keys())

    # Step 1: Start with an empty folder, so old crops from an earlier run don't stay.
    os.makedirs(crops_dir, exist_ok=True)
    for old_file in os.listdir(crops_dir):
        if old_file.endswith(".png"):
            os.remove(os.path.join(crops_dir, old_file))

    # Step 2: Cut every date box of every chosen photo.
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

    print(folder + ": " + str(len(places)) + " photos, " + str(saved) + " crops saved, "
          + str(skipped) + " boxes skipped (sideways or too small)")
    print("  saved to " + crops_dir)


# -------------------------------------------------------------------
# 2. MAKE THE CROPS
# -------------------------------------------------------------------
if __name__ == "__main__":
    # Step 1: The training crops the VAE learns from.
    make_crops("train", TRAIN_PLACES, TRAIN_CROPS_DIR)

    # Step 2: The real crops to compare with: every evaluation photo.
    evaluation_count = len(load_labels("evaluation"))
    make_crops("evaluation", list(range(evaluation_count)), EVALUATION_CROPS_DIR)
