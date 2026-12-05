"""
measure_samples.py - we give scores to one folder of date pictures (PP-16, part 2 of 2).

The folder can have 8-bit 128 x 32 grayscale PNGs from anywhere (real crops, VAE
samples or GAN samples), so we measure all of them same way:
  - readability: share of pictures where text reader read something that look like a date
  - realism: scanner CNN average date score, from 0 to 1
  - diversity: average pixel difference between random pairs of pictures,
    from 0 (all same) to 1

What we do in this file:
  Step 1: settings - how many random pairs, and the seed
  Step 2: helper functions - load pictures, and one function for each score
  Step 3: load the folder, then print the 3 scores

Run from the project folder, with the folder to measure:
    backend/.venv/bin/python models/vae/measure_samples.py models/vae/data/crops/real_evaluation
"""

import os
import random
import sys

import numpy as np
from PIL import Image

# Scanner text reader and CNN are in models/cnn, so we add that folder to Python
# search path. When we import read_date it load the CNN (takes few seconds).
VAE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(VAE_DIR, "..", "cnn"))
from read_date import looks_like_date, model, read_text

# -------------------------------------------------------------------
# Step 1: settings - how many random pairs, and the seed
# -------------------------------------------------------------------
# Diversity use 2,000 random pairs. The seed pick same pairs every run.
PAIRS = 2000
SEED = 0


# -------------------------------------------------------------------
# Step 2: helper functions - load pictures, and one function for each score
# -------------------------------------------------------------------
# 2.1: load the pictures
def load_pictures(folder):
    """Load every 8-bit 128 x 32 PNG in folder as grayscale, also give back how many we skipped."""
    pictures = []
    skipped = 0
    # 2.1.1: we go through every file in folder, in sorted order.
    for name in sorted(os.listdir(folder)):
        # .png or .PNG, both count.
        if not name.lower().endswith(".png"):
            continue
        with Image.open(os.path.join(folder, name)) as picture:
            # 2.1.2: we skip 16-bit picture. It get cut down when turned into 8-bit gray,
            # so its score would be wrong.
            if picture.mode.startswith("I") or picture.mode == "F":
                skipped = skipped + 1
                continue
            picture = picture.convert("L")
        # 2.1.3: we skip picture that is not 128 x 32, and keep the rest.
        if picture.size != (128, 32):
            skipped = skipped + 1
            continue
        pictures.append(picture)
    return pictures, skipped


# 2.2: readability score
def readability(pictures):
    """Share of pictures where text reader read something that look like a date."""
    readable = 0
    # 2.2.1: we go through each picture and count the ones that read like a date.
    for picture in pictures:
        # Reader read the whole picture as one line, like a date box in the scanner.
        text = read_text(picture.convert("RGB"), (0, 0, 128, 32))
        if looks_like_date(text):
            readable = readable + 1
    # 2.2.2: we divide by how many pictures, so answer is from 0 to 1.
    return readable / len(pictures)


# 2.3: realism score
def realism(pictures):
    """The CNN average date score for the pictures."""
    # 2.3.1: same steps like score_boxes in read_date.py: scale pixels to 0-1, add the channel.
    crops = []
    for picture in pictures:
        crops.append(np.array(picture, dtype="float32") / 255.0)
    crops = np.expand_dims(np.array(crops), -1)
    # 2.3.2: CNN give each picture a date score, we take the average.
    scores = model.predict(crops, verbose=0)
    return float(np.mean(scores))


# 2.4: diversity score
def diversity(pictures):
    """Average pixel difference between random pairs of pictures."""
    # 2.4.1: we set the seed, so we get same random pairs every run.
    random.seed(SEED)
    total = 0.0
    # 2.4.2: for each pair we pick 2 different pictures and add up how different the pixels are.
    for pair in range(PAIRS):
        first, second = random.sample(range(len(pictures)), 2)
        first_pixels = np.array(pictures[first], dtype="float32") / 255.0
        second_pixels = np.array(pictures[second], dtype="float32") / 255.0
        total = total + float(np.mean(np.abs(first_pixels - second_pixels)))
    # 2.4.3: we divide by number of pairs to get the average.
    return total / PAIRS


# -------------------------------------------------------------------
# Step 3: load the folder, then print the 3 scores
# -------------------------------------------------------------------
if __name__ == "__main__":
    # 3.1: we check the folder name was given.
    if len(sys.argv) != 2:
        print("Give the folder to measure, for example:")
        print("  backend/.venv/bin/python models/vae/measure_samples.py models/vae/data/crops/real_evaluation")
        sys.exit(1)

    # 3.2: we load the pictures, we need at least 2 for the diversity pairs.
    folder = sys.argv[1]
    pictures, skipped = load_pictures(folder)
    if len(pictures) < 2:
        print("The folder needs at least 2 PNGs of 128 x 32 pixels.")
        sys.exit(1)

    # 3.3: we print how many pictures, then the 3 scores.
    print("Folder:", folder)
    print("Pictures:", len(pictures), "(skipped, not 8-bit 128 x 32:", str(skipped) + ")")
    print(f"Readability: {readability(pictures):.2f}")
    print(f"Realism:     {realism(pictures):.2f}")
    print(f"Diversity:   {diversity(pictures):.3f}")
