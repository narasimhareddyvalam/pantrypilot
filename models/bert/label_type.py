"""
label_type.py - BERT part step 4 of 4 (PP-04), here we use the trained BERT to find the label type of a date.

find_label_type(text) give the label type of a date (expiration, best_before,
sell_by, manufacturing or other) from the text around it. It use the BERT model
that train_bert.py saved in models/bert/label_model/. The text is the date line
and its nearby lines joined with " | ", same as label_text() in
models/cnn/read_date.py make it.

What we do in this file:
  Step 1: settings - load the saved BERT model one time.
  Step 2: find_label_type - BERT give 5 scores for the text, we turn them into chances and pick the best type.
  Step 3: when run from terminal, we try it on one line.

Run from the project folder to try one line:
    backend/.venv/bin/python models/bert/label_type.py "2022.08.31 | Best before: | NET WT 500g"
"""

import os
import sys
import threading

import keras_hub
import numpy as np

from make_train_lines import LABEL_TYPES

# -------------------------------------------------------------------
# SETTINGS - load the model
# -------------------------------------------------------------------
# Step 1: settings - load the saved BERT model one time
BERT_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.join(BERT_DIR, "label_model")

# 1.1: load the model one time, when this file start. label_model/ is a KerasHub
# "preset": a folder with the model settings, weights and word list, so loading
# it need no internet.
model = keras_hub.models.BertTextClassifier.from_preset(MODEL_DIR)

# 1.2: only one line at a time go through the model, so two scans at same time
# (two phones using the app) don't get in each other's way.
label_lock = threading.Lock()


# -------------------------------------------------------------------
# FIND THE LABEL TYPE
# -------------------------------------------------------------------
# Step 2: find_label_type - BERT give 5 scores for the text, we turn them into chances and pick the best type
def find_label_type(text):
    """Give back (label type, how sure from 0 to 1) for the text around a date."""
    # 2.1: BERT give 5 raw scores. predict_on_batch run the model one time on a
    # list of texts (here list of one), and [0] is this text's row of 5 raw scores.
    # Not like predict, it also work on Windows, where KerasHub have no
    # tensorflow-text, and it is much faster for one line.
    with label_lock:
        scores = model.predict_on_batch([text])[0]

    # 2.2: softmax turn the 5 raw scores into chances that add up to 1.
    # We take away the biggest score first to keep numbers small, chances come out the same.
    chances = np.exp(scores - np.max(scores))
    chances = chances / np.sum(chances)

    # 2.3: pick the type with the biggest chance
    best = int(np.argmax(chances))
    return LABEL_TYPES[best], float(chances[best])


# -------------------------------------------------------------------
# MAIN
# -------------------------------------------------------------------
if __name__ == "__main__":
    # Step 3: when run from terminal, we try it on one line.
    # We show an example if no line given.
    if len(sys.argv) > 1:
        label_type, sure = find_label_type(sys.argv[1])
        print(f"{label_type} (sure: {sure:.2f})")
    else:
        print('Give a line to read, for example: "2022.08.31 | Best before: | NET WT 500g"')
