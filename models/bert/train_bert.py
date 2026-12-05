"""
train_bert.py - BERT part step 3 of 4 (PP-04), here we teach a small BERT the five label types.

We use bert_tiny_en_uncased from KerasHub. It learn from the practice lines
(make_train_lines.py) and from real labelled lines of the evaluation photos
(real_lines.csv). Then we test it on the separate test lines (test_lines.csv),
next to simple keyword rules, and save it in models/bert/label_model/.

What we do in this file:
  Step 1: settings - files and training numbers.
  Step 2: helper functions to read lines, the keyword rules and printing the scores.
  Step 3: load practice and real lines, split real lines into train and validation
          (validation = lines we keep aside to check the model).
  Step 4: load the test lines.
  Step 5: load the pre-trained BERT with a new last layer for 5 label types.
  Step 6: train it for 2 epochs.
  Step 7: test BERT and the keyword rules on the test lines, print the scores.
  Step 8: save the model.

Run from the project folder:
    backend/.venv/bin/python models/bert/train_bert.py
"""

import csv
import os
import re

import keras
import keras_hub
import numpy as np

from make_train_lines import KEYWORDS, LABEL_TYPES, SEPARATOR, TRAIN_FILE

# -------------------------------------------------------------------
# SETTINGS - files and training numbers
# -------------------------------------------------------------------
# Step 1: settings - files and training numbers
BERT_DIR = os.path.dirname(os.path.abspath(__file__))
REAL_FILE = os.path.join(BERT_DIR, "real_lines.csv")
TEST_FILE = os.path.join(BERT_DIR, "test_lines.csv")
MODEL_DIR = os.path.join(BERT_DIR, "label_model")

PRESET = "bert_tiny_en_uncased"     # the smallest English BERT: 4.4 million weights, 18 MB
SEQUENCE_LENGTH = 64                # fit all practice lines and all but 3 real ones (they lose only end junk)
FIRST_VALIDATION_PHOTO = "test_00533.jpg"   # evaluation photos from here on (last 20%) check training
REAL_REPEATS = 3                    # we use each real line 3 times, so they count more (see Step 6)
EPOCHS = 2                          # we pick this with the validation loss, see Step 6
BATCH_SIZE = 32
LEARNING_RATE = 1e-4
DATE_PATTERN = r"\d{1,4}[./ -]\d{1,4}"   # same date pattern as read_date.py


# -------------------------------------------------------------------
# HELPER FUNCTIONS
# -------------------------------------------------------------------
# Step 2: helper functions to read lines, the keyword rules and printing the scores
# 2.1: read a CSV of lines
def load_lines(path):
    """Read a CSV of lines and give back its rows as list of dictionaries."""
    with open(path, encoding="utf-8") as file:
        return list(csv.DictReader(file))


# 2.2: split rows into texts and label numbers
def texts_and_numbers(rows):
    """Split rows into their texts and their label numbers (0-4)."""
    texts = []
    numbers = []
    for row in rows:
        texts.append(row["text"])
        numbers.append(LABEL_TYPES.index(row["label"]))
    return texts, np.array(numbers)


# 2.3: find which label type a piece of text have a keyword for
def find_keyword_type(segment):
    """Give back the label type whose English word show up in this piece of text, or None."""
    for label_type in KEYWORDS:
        for keyword in KEYWORDS[label_type]:
            # \b mean a word edge, so "PRO" match "PRO:13.11" but not "PROTEIN".
            # re.escape make the dot in "EXP." a plain dot, not "any character".
            if re.search(r"\b" + re.escape(keyword) + r"\b", segment.upper()):
                return label_type
    return None


# 2.4: the keyword rules, our simple baseline to compare with BERT
def rule_label_type(text):
    """Simple baseline: we decide the label type with English keyword rules."""
    segments = text.split(SEPARATOR)

    # Rule 1: label word on the date line itself decide.
    found = find_keyword_type(segments[0])
    if found is not None:
        return found

    # Rules 2 and 3: if not, the nearest line with a label word and no date of
    # its own decide. A label word with its own date belong to that date, so we skip it.
    for segment in segments[1:]:
        found = find_keyword_type(segment)
        if found is not None and re.search(DATE_PATTERN, segment) is None:
            return found

    # Rule 4: no label word count, so the type is other.
    return "other"


# 2.5: print how often BERT and the rules are right
def print_scores(title, rows, bert_answers, rule_answers):
    """Print how often BERT and the rules give the right label for each line."""
    # 2.5.1: count right answers for BERT and for the rules
    bert_right = 0
    rules_right = 0
    for i in range(len(rows)):
        if bert_answers[i] == rows[i]["label"]:
            bert_right += 1
        if rule_answers[i] == rows[i]["label"]:
            rules_right += 1
    # 2.5.2: print the share of right answers
    count = len(rows)
    if count > 0:
        # :34 and :4d pad title and count to fixed width, so the columns line up.
        print(f"  {title:34} {count:4d} lines   BERT {bert_right / count:.2f}   rules {rules_right / count:.2f}")


# -------------------------------------------------------------------
# DATA
# -------------------------------------------------------------------
# Step 3: load practice and real lines, split real lines into train and validation
#         (validation = lines we keep aside to check the model).
# 3.1: load practice lines and real labelled lines. We split real lines by
# photo: most teach BERT, last 20% of photos check training.
practice_rows = load_lines(TRAIN_FILE)
real_rows = load_lines(REAL_FILE)
real_train_rows = []
validation_rows = []
for row in real_rows:
    # Photo names are test_00001.jpg to test_00665.jpg, so they sort in order.
    if row["photo"] < FIRST_VALIDATION_PHOTO:
        real_train_rows.append(row)
    else:
        validation_rows.append(row)

# 3.2: train on all practice lines, plus every real line REAL_REPEATS times.
# (A list times 3 is the list three times in a row.)
x_train, y_train = texts_and_numbers(practice_rows + real_train_rows * REAL_REPEATS)
x_val, y_val = texts_and_numbers(validation_rows)
print("Training lines:", len(practice_rows), "practice +", len(real_train_rows), "real (each used", REAL_REPEATS, "times)")
print("Validation lines:", len(validation_rows), "real")

# Step 4: load the test lines.
# They come from training photos img_00701.jpg to img_01102.jpg.
# Nothing learn from them and no setting was picked with them, we use them only at the end.
test_rows = load_lines(TEST_FILE)
print("Test lines:", len(test_rows), "real")

# -------------------------------------------------------------------
# BUILD THE MODEL
# -------------------------------------------------------------------
# Step 5: load the pre-trained BERT with a new last layer for 5 label types.
# A "preset" is KerasHub name for a saved model folder: settings, weights and
# word list. First run download this one (about 17 MB) one time.
# The preprocessor turn text into word pieces ("expiry" -> "ex", "##pi", "##ry")
# and cut every line to SEQUENCE_LENGTH pieces, not the default 512.
# The seed fix the random start of the new last layer, so run again give
# same numbers.
keras.utils.set_random_seed(0)
preprocessor = keras_hub.models.BertTextClassifierPreprocessor.from_preset(
    PRESET, sequence_length=SEQUENCE_LENGTH
)
model = keras_hub.models.BertTextClassifier.from_preset(
    PRESET, preprocessor=preprocessor, num_classes=len(LABEL_TYPES)
)

# -------------------------------------------------------------------
# TRAIN
# -------------------------------------------------------------------
# Step 6: train it for 2 epochs.
# Here we train the model. It give 5 raw scores (logits), one per label type.
# SparseCategoricalCrossentropy compare them with the right label number.
# Lines go in same fixed order every epoch: practice lines first (mixed one time
# in make_train_lines.py), then real lines 3 times. So every epoch end on real
# text. shuffle=False say this: KerasHub give Keras the lists in a form Keras
# can't shuffle anyway.
# Tuning notes:
# - When trained on practice lines only, BERT gave a label type to many real lines
#   that have no label word: made-up "other" lines look too clean next to real
#   OCR text. So we added the real lines, and moved the test to new photos.
# - Try runs (learning rate 1e-4 or 3e-4, real lines used once or 3 times,
#   12 epochs) we checked on validation lines only. Lowest validation loss was
#   1e-4 with real lines 3 times, at epoch 2. After that validation loss go up:
#   BERT start to memorize its training lines.
# - After a review added maker lines and nearest-word examples to the practice
#   lines, a second round compared this fixed order with lines shuffled one time.
#   Fixed order had the lower validation loss (0.34 against 0.42).
# 6.1: compile with Adam and the loss
model.compile(
    optimizer=keras.optimizers.Adam(LEARNING_RATE),
    loss=keras.losses.SparseCategoricalCrossentropy(from_logits=True),
    metrics=["accuracy"],
)
# 6.2: train, lines go in fixed order (shuffle=False)
model.fit(x=x_train, y=y_train, validation_data=(x_val, y_val), epochs=EPOCHS, batch_size=BATCH_SIZE,
          shuffle=False)

# -------------------------------------------------------------------
# TEST
# -------------------------------------------------------------------
# Step 7: test BERT and the keyword rules on the test lines, print the scores.
# 7.1: ask BERT and the keyword rules about every test line
test_texts, _ = texts_and_numbers(test_rows)
scores = model.predict(test_texts, verbose=0)
bert_answers = []
rule_answers = []
for i in range(len(test_rows)):
    bert_answers.append(LABEL_TYPES[int(np.argmax(scores[i]))])
    rule_answers.append(rule_label_type(test_texts[i]))

# 7.2: print the scores: all lines, then by language of the label word
# (practice lines only have English words), then by label type.
print()
print("Test lines (share of lines where the answer matches the label):")
print_scores("all lines", test_rows, bert_answers, rule_answers)
for language in ["english", "none", "other_language"]:
    picked = [i for i in range(len(test_rows)) if test_rows[i]["keyword_language"] == language]
    print_scores("label word: " + language, [test_rows[i] for i in picked],
                 [bert_answers[i] for i in picked], [rule_answers[i] for i in picked])
print()
print("By label type:")
for label_type in LABEL_TYPES:
    picked = [i for i in range(len(test_rows)) if test_rows[i]["label"] == label_type]
    print_scores(label_type, [test_rows[i] for i in picked],
                 [bert_answers[i] for i in picked], [rule_answers[i] for i in picked])

# -------------------------------------------------------------------
# SAVE
# -------------------------------------------------------------------
# Step 8: save the model.
# We compile again with a fresh optimizer, then save. Optimizer memory is
# only needed to keep training, leave it out make the saved model 18 MB, not 53 MB.
model.compile(
    optimizer=keras.optimizers.Adam(LEARNING_RATE),
    loss=keras.losses.SparseCategoricalCrossentropy(from_logits=True),
)
model.save_to_preset(MODEL_DIR)
print()
print("Saved to", MODEL_DIR)
