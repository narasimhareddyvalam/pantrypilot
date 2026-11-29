"""
measure_samples.py - PP-16, step 2 of 2.

Scores any folder of 8-bit 128 x 32 grayscale PNGs (the real crops, the VAE's
samples or the GAN's samples), so they are all measured the same way:
  - readability: the share of pictures where the text reader reads something
    that looks like a date
  - realism: the scanner CNN's average date score, from 0 to 1
  - diversity: the average pixel difference between random pairs of pictures,
    from 0 (all the same) to 1

Run from the project folder, with the folder to measure:
    backend/.venv/bin/python models/vae/measure_samples.py models/vae/data/crops/real_evaluation
"""

import os
import random
import sys

import numpy as np
from PIL import Image

# The scanner's reader and CNN live in models/cnn, so that folder is added to
# Python's search path. Importing read_date loads the CNN (a few seconds).
VAE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(VAE_DIR, "..", "cnn"))
from read_date import looks_like_date, model, read_text

# -------------------------------------------------------------------
# SETTINGS
# -------------------------------------------------------------------
# Diversity uses 2,000 random pairs. The seed picks the same pairs every run.
PAIRS = 2000
SEED = 0


# -------------------------------------------------------------------
# 1. HELPER FUNCTIONS
# -------------------------------------------------------------------
def load_pictures(folder):
    """Load every 8-bit 128 x 32 PNG in the folder as grayscale. Also returns how many were skipped."""
    pictures = []
    skipped = 0
    for name in sorted(os.listdir(folder)):
        # .png or .PNG both count.
        if not name.lower().endswith(".png"):
            continue
        with Image.open(os.path.join(folder, name)) as picture:
            # A 16-bit picture would be cut down when turned into 8-bit gray,
            # so it would be scored wrong. It is skipped instead.
            if picture.mode.startswith("I") or picture.mode == "F":
                skipped = skipped + 1
                continue
            picture = picture.convert("L")
        if picture.size != (128, 32):
            skipped = skipped + 1
            continue
        pictures.append(picture)
    return pictures, skipped


def readability(pictures):
    """Share of pictures where the text reader reads something that looks like a date."""
    readable = 0
    for picture in pictures:
        # The reader reads the whole picture as one line, like a date box in the scanner.
        text = read_text(picture.convert("RGB"), (0, 0, 128, 32))
        if looks_like_date(text):
            readable = readable + 1
    return readable / len(pictures)


def realism(pictures):
    """The CNN's average date score for the pictures."""
    # Same steps as score_boxes in read_date.py: scale to 0-1, add the channel.
    crops = []
    for picture in pictures:
        crops.append(np.array(picture, dtype="float32") / 255.0)
    crops = np.expand_dims(np.array(crops), -1)
    scores = model.predict(crops, verbose=0)
    return float(np.mean(scores))


def diversity(pictures):
    """Average pixel difference between random pairs of pictures."""
    random.seed(SEED)
    total = 0.0
    for pair in range(PAIRS):
        first, second = random.sample(range(len(pictures)), 2)
        first_pixels = np.array(pictures[first], dtype="float32") / 255.0
        second_pixels = np.array(pictures[second], dtype="float32") / 255.0
        total = total + float(np.mean(np.abs(first_pixels - second_pixels)))
    return total / PAIRS


# -------------------------------------------------------------------
# 2. MEASURE ONE FOLDER
# -------------------------------------------------------------------
if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Give the folder to measure, for example:")
        print("  backend/.venv/bin/python models/vae/measure_samples.py models/vae/data/crops/real_evaluation")
        sys.exit(1)

    folder = sys.argv[1]
    pictures, skipped = load_pictures(folder)
    if len(pictures) < 2:
        print("The folder needs at least 2 PNGs of 128 x 32 pixels.")
        sys.exit(1)

    print("Folder:", folder)
    print("Pictures:", len(pictures), "(skipped, not 8-bit 128 x 32:", str(skipped) + ")")
    print(f"Readability: {readability(pictures):.2f}")
    print(f"Realism:     {realism(pictures):.2f}")
    print(f"Diversity:   {diversity(pictures):.3f}")
