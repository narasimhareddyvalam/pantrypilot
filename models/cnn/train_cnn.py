"""
train_cnn.py - second file of the CNN part (PP-03, step 2 of 3), here we train the date CNN.

The CNN look at one text-box crop and give a score from 0 to 1: how much it think
the box hold a date. We use models/cnn/data/crops.npz from prepare_data.py.

What we do in this file:
  Step 1: settings - files and training numbers.
  Step 2: load the crops and make pixels 0-1.
  Step 3: split train / validation by photo (validation = photos we keep aside to check the model).
  Step 4: give date crops more weight (they are few).
  Step 5: build a small CNN.
  Step 6: train it for 14 epochs.
  Step 7: check it on validation photos and save to models/cnn/date_cnn.keras.

Run from the project folder:
    backend/.venv/bin/python models/cnn/train_cnn.py
"""

import os

import numpy as np
import tensorflow as tf
from tensorflow.keras import layers, models

# -------------------------------------------------------------------
# SETTINGS - files and training numbers
# -------------------------------------------------------------------
# Step 1: settings - files and training numbers
CNN_DIR = os.path.dirname(os.path.abspath(__file__))
CROPS_FILE = os.path.join(CNN_DIR, "data", "crops.npz")
MODEL_FILE = os.path.join(CNN_DIR, "date_cnn.keras")

FIRST_VALIDATION_PHOTO = 340   # photos 0-339 train the CNN, photos 340-399 check it
EPOCHS = 14                    # we pick this with the validation loss, see Step 6.2
BATCH_SIZE = 64

# -------------------------------------------------------------------
# DATA PREPARATION
# -------------------------------------------------------------------
# Step 2: load the crops and make pixels 0-1.
# Every pixel go from 0-255 to 0-1, same as LAB8P1.
data = np.load(CROPS_FILE)
crops = data["crops"].astype("float32") / 255.0
labels = data["labels"]
photo_numbers = data["photo_numbers"]

# 2.1: Keras want a channel number for grey pictures:
# (number of crops, 32, 128) become (number of crops, 32, 128, 1).
crops = np.expand_dims(crops, -1)

# Step 3: split train / validation by photo (validation = photos we keep aside to check the model).
# All crops of one photo go to same side.
# If one photo have crops on both sides, validation score look better than it really is.
is_training = photo_numbers < FIRST_VALIDATION_PHOTO
is_validation = photo_numbers >= FIRST_VALIDATION_PHOTO
x_train = crops[is_training]
y_train = labels[is_training]
x_val = crops[is_validation]
y_val = labels[is_validation]
print("Training crops:", len(x_train), "| validation crops:", len(x_val))

# Step 4: give date crops more weight (they are few).
# Only about 1 training crop in 24 is a date. With no help, the CNN learn
# to always say "not date" and still get about 96% accuracy.
# So with class_weight one date crop count same as about 22 not-date crops
# (exact weight is printed below), then both groups weigh the same in total.
number_of_dates = int(y_train.sum())
number_of_not_dates = len(y_train) - number_of_dates
class_weight = {0: 1.0, 1: number_of_not_dates / number_of_dates}
print(f"Date crops in training: {number_of_dates} | weight for a date crop: {class_weight[1]:.2f}")

# -------------------------------------------------------------------
# BUILD THE CNN
# -------------------------------------------------------------------
# Step 5: build a small CNN.
# 5.1: fix the random start, so run again give same result
tf.keras.utils.set_random_seed(0)

# 5.2: the CNN layers, one after the other
model = models.Sequential([
    layers.Input(shape=(32, 128, 1)),
    # 5.2.1: two Conv2D + MaxPooling2D blocks find small shapes in the crop (digits, dots, letters)
    layers.Conv2D(16, 3, activation="relu", padding="same"),
    layers.MaxPooling2D(2),
    layers.Conv2D(32, 3, activation="relu", padding="same"),
    layers.MaxPooling2D(2),
    # 5.2.2: Flatten and a dense layer with 64 units turn the shapes into one score
    layers.Flatten(),
    layers.Dense(64, activation="relu"),
    # 5.2.3: last layer use sigmoid, so score is between 0 (not date) and 1 (date)
    layers.Dense(1, activation="sigmoid"),
])
model.summary()

# -------------------------------------------------------------------
# TRAIN
# -------------------------------------------------------------------
# Step 6: train it for 14 epochs.
# 6.1: binary_crossentropy is the normal loss for yes/no answer.
# Precision and recall show how good we find the date crops.
model.compile(
    optimizer="adam",
    loss="binary_crossentropy",
    metrics=[
        "accuracy",
        tf.keras.metrics.Precision(name="precision"),
        tf.keras.metrics.Recall(name="recall"),
    ],
)

# 6.2: here we train the model and check on validation photos after each epoch.
# Tuning note: first run was 10 epochs (validation loss 0.12). Then a 30-epoch try,
# checked on validation photos, show validation loss still go down until epoch 14
# (0.07) and go up after about epoch 17, because CNN start to memorize the training
# crops. So we stop after 14 epochs.
model.fit(
    x_train,
    y_train,
    validation_data=(x_val, y_val),
    epochs=EPOCHS,
    batch_size=BATCH_SIZE,
    class_weight=class_weight,
)

# -------------------------------------------------------------------
# CHECK AND SAVE
# -------------------------------------------------------------------
# Step 7: check it on validation photos and save to models/cnn/date_cnn.keras.
# 7.1: score validation crops with the final model (cut-off 0.5).
# return_dict=True give the scores by name (a dict), not a list.
results = model.evaluate(x_val, y_val, verbose=0, return_dict=True)
print()
print("Validation (photos 340-399, score cut-off 0.5):")
print(f"  accuracy:  {results['accuracy']:.2f}")
print(f"  precision: {results['precision']:.2f}  (of the crops called date, how many are dates)")
print(f"  recall:    {results['recall']:.2f}  (of the date crops, how many were found)")

# 7.2: save the model
model.save(MODEL_FILE)
print("Saved to", MODEL_FILE)
