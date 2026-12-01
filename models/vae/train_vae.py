"""
train_vae.py - PP-17.

Trains a small VAE (variational autoencoder) on the real training date crops
from make_crops.py, then makes 500 new date pictures from random numbers.
Saves the decoder (the app's Scan tab uses it), a sample grid for the slides
and the run settings next to this file.

Run from the project folder, after make_crops.py:
    backend/.venv/bin/python models/vae/train_vae.py
"""

import json
import os

import keras
import numpy as np
import tensorflow as tf
from keras import layers
from PIL import Image

# -------------------------------------------------------------------
# SETTINGS
# -------------------------------------------------------------------
VAE_DIR = os.path.dirname(os.path.abspath(__file__))
TRAIN_CROPS_DIR = os.path.join(VAE_DIR, "data", "crops", "train")
# The samples are kept in Git (about 1 MB), so anyone can measure the same pictures.
SAMPLES_DIR = os.path.join(VAE_DIR, "samples")
# The decoder is kept in Git too (about 2 MB), so the app can make new pictures.
DECODER_FILE = os.path.join(VAE_DIR, "vae_decoder.keras")
GRID_FILE = os.path.join(VAE_DIR, "sample_grid.png")
SETTINGS_FILE = os.path.join(VAE_DIR, "run_settings.json")

SEED = 0                 # same seed, same results on the same computer
LATENT_SIZE = 32         # how many hidden numbers describe one picture
EPOCHS = 100             # rounds over all the training crops, set before training
BATCH_SIZE = 32
LEARNING_RATE = 0.001
NUMBER_OF_SAMPLES = 500  # new pictures to make for the measures
GRID_COLUMNS = 4         # the sample grid is 4 pictures wide and 8 high
GRID_ROWS = 8


# -------------------------------------------------------------------
# 1. HELPER FUNCTIONS
# -------------------------------------------------------------------
def load_crops(folder):
    """Load every training crop as numbers from 0 to 1, shape (count, 32, 128, 1)."""
    crops = []
    for name in sorted(os.listdir(folder)):
        if name.endswith(".png"):
            with Image.open(os.path.join(folder, name)) as picture:
                crops.append(np.array(picture.convert("L"), dtype="float32") / 255.0)
    return np.expand_dims(np.array(crops), -1)


def build_encoder():
    """Picture in, two lists of hidden numbers out: the middle (mean) and the spread (log variance)."""
    picture = keras.Input(shape=(32, 128, 1))
    x = layers.Conv2D(32, 3, strides=2, padding="same", activation="relu")(picture)  # 16 x 64
    x = layers.Conv2D(64, 3, strides=2, padding="same", activation="relu")(x)        # 8 x 32
    x = layers.Flatten()(x)
    x = layers.Dense(128, activation="relu")(x)
    mean = layers.Dense(LATENT_SIZE)(x)
    log_variance = layers.Dense(LATENT_SIZE)(x)
    return keras.Model(picture, [mean, log_variance])


def build_decoder():
    """Hidden numbers in, a 32 x 128 picture out, with pixels from 0 to 1."""
    numbers = keras.Input(shape=(LATENT_SIZE,))
    x = layers.Dense(8 * 32 * 64, activation="relu")(numbers)
    x = layers.Reshape((8, 32, 64))(x)
    x = layers.Conv2DTranspose(64, 3, strides=2, padding="same", activation="relu")(x)  # 16 x 64
    x = layers.Conv2DTranspose(32, 3, strides=2, padding="same", activation="relu")(x)  # 32 x 128
    picture = layers.Conv2D(1, 3, padding="same", activation="sigmoid")(x)
    return keras.Model(numbers, picture)


def vae_losses(batch):
    """The two scores the VAE learns from: rebuild loss and KL loss."""
    mean, log_variance = encoder(batch)

    # Step 1: Pick hidden numbers near the middle, plus a bit of random noise.
    noise = tf.random.normal(tf.shape(mean))
    hidden = mean + tf.exp(0.5 * log_variance) * noise
    rebuilt = decoder(hidden)

    # Step 2: Rebuild loss: how far each rebuilt picture is from the real one,
    # added up over all its pixels.
    pixel_loss = keras.losses.binary_crossentropy(batch, rebuilt)
    rebuild_loss = tf.reduce_mean(tf.reduce_sum(pixel_loss, axis=[1, 2]))

    # Step 3: KL loss: keeps the hidden numbers close to a normal bell curve,
    # so random numbers can be turned into new pictures later.
    kl = -0.5 * (1 + log_variance - tf.square(mean) - tf.exp(log_variance))
    kl_loss = tf.reduce_mean(tf.reduce_sum(kl, axis=1))
    return rebuild_loss, kl_loss


def train_step(batch):
    """One learning step on one batch of crops."""
    with tf.GradientTape() as tape:
        rebuild_loss, kl_loss = vae_losses(batch)
        loss = rebuild_loss + kl_loss
    weights = encoder.trainable_weights + decoder.trainable_weights
    gradients = tape.gradient(loss, weights)
    optimizer.apply_gradients(zip(gradients, weights))
    return float(rebuild_loss), float(kl_loss)


def to_picture(sample):
    """Turn one sample (numbers from 0 to 1) into a grayscale picture."""
    pixels = np.round(sample * 255).astype(np.uint8)
    return Image.fromarray(pixels)


# -------------------------------------------------------------------
# 2. TRAIN THE VAE AND MAKE NEW PICTURES
# -------------------------------------------------------------------
if __name__ == "__main__":
    # Step 1: Set the seed and load the training crops.
    keras.utils.set_random_seed(SEED)
    crops = load_crops(TRAIN_CROPS_DIR)
    print("Training crops:", len(crops))

    # Step 2: Build the two halves and the optimizer.
    encoder = build_encoder()
    decoder = build_decoder()
    optimizer = keras.optimizers.Adam(LEARNING_RATE)

    # Step 3: Train. Every epoch goes through all the crops once, in a new random order.
    for epoch in range(1, EPOCHS + 1):
        order = np.random.permutation(len(crops))
        total_rebuild = 0.0
        total_kl = 0.0
        steps = 0
        for start in range(0, len(crops), BATCH_SIZE):
            batch = crops[order[start:start + BATCH_SIZE]]
            rebuild_loss, kl_loss = train_step(batch)
            total_rebuild = total_rebuild + rebuild_loss
            total_kl = total_kl + kl_loss
            steps = steps + 1
        if epoch == 1 or epoch % 10 == 0:
            print(f"Epoch {epoch}: rebuild loss {total_rebuild / steps:.1f}, KL loss {total_kl / steps:.1f}")

    # Step 4: Make new pictures from random numbers and save them as PNGs.
    os.makedirs(SAMPLES_DIR, exist_ok=True)
    for old_file in os.listdir(SAMPLES_DIR):
        if old_file.endswith(".png"):
            os.remove(os.path.join(SAMPLES_DIR, old_file))
    random_numbers = np.random.normal(size=(NUMBER_OF_SAMPLES, LATENT_SIZE)).astype("float32")
    samples = decoder.predict(random_numbers, verbose=0)[:, :, :, 0]
    for number, sample in enumerate(samples):
        to_picture(sample).save(os.path.join(SAMPLES_DIR, "vae_" + str(number).zfill(3) + ".png"))
    print("Saved", NUMBER_OF_SAMPLES, "samples to", SAMPLES_DIR)

    # Step 5: Put the first 32 samples in one grid picture for the slides.
    grid = Image.new("L", (128 * GRID_COLUMNS, 32 * GRID_ROWS))
    for number in range(GRID_COLUMNS * GRID_ROWS):
        column = number % GRID_COLUMNS
        row = number // GRID_COLUMNS
        grid.paste(to_picture(samples[number]), (column * 128, row * 32))
    grid.save(GRID_FILE)
    print("Saved the sample grid to", GRID_FILE)

    # Step 6: Save the decoder and the run settings.
    decoder.save(DECODER_FILE)
    settings = {
        "seed": SEED,
        "latent_size": LATENT_SIZE,
        "epochs": EPOCHS,
        "batch_size": BATCH_SIZE,
        "learning_rate": LEARNING_RATE,
        "training_photos": "img_00001-img_00340 and img_00401-img_00700",
        "training_crops": len(crops),
        "final_rebuild_loss": round(total_rebuild / steps, 1),
        "final_kl_loss": round(total_kl / steps, 1),
        "samples": NUMBER_OF_SAMPLES,
        "tensorflow": tf.__version__,
        "keras": keras.__version__,
    }
    with open(SETTINGS_FILE, "w") as settings_file:
        json.dump(settings, settings_file, indent=2)
    print("Saved the run settings to", SETTINGS_FILE)
