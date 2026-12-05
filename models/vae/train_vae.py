"""
train_vae.py - we train a small VAE (variational autoencoder) that make new date pictures (PP-17).

The VAE learn from the real training date crops from make_crops.py, then we make
500 new date pictures from random numbers. We save the decoder (app Scan tab use it),
a sample grid for the slides and the run settings next to this file.

What we do in this file:
  Step 1: settings - file places and training numbers
  Step 2: helper functions - load crops, build encoder and decoder, losses, one train step
  Step 3: train the VAE, make 500 new pictures, save grid, decoder and settings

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
# Step 1: settings - file places and training numbers
# -------------------------------------------------------------------
# 1.1: file places
VAE_DIR = os.path.dirname(os.path.abspath(__file__))
TRAIN_CROPS_DIR = os.path.join(VAE_DIR, "data", "crops", "train")
# We keep the samples in Git (about 1 MB), so anyone can measure same pictures.
SAMPLES_DIR = os.path.join(VAE_DIR, "samples")
# We keep the decoder in Git too (about 2 MB), so the app can make new pictures.
DECODER_FILE = os.path.join(VAE_DIR, "vae_decoder.keras")
GRID_FILE = os.path.join(VAE_DIR, "sample_grid.png")
SETTINGS_FILE = os.path.join(VAE_DIR, "run_settings.json")

# 1.2: training numbers
SEED = 0                 # same seed, same results on the same computer
LATENT_SIZE = 32         # how many hidden numbers describe one picture
EPOCHS = 100             # rounds over all the training crops, set before training
BATCH_SIZE = 32
LEARNING_RATE = 0.001
NUMBER_OF_SAMPLES = 500  # new pictures to make for the measures
GRID_COLUMNS = 4         # the sample grid is 4 pictures wide and 8 high
GRID_ROWS = 8


# -------------------------------------------------------------------
# Step 2: helper functions - load crops, build encoder and decoder, losses, one train step
# -------------------------------------------------------------------
# 2.1: load the training crops
def load_crops(folder):
    """Load every training crop as numbers from 0 to 1, shape (count, 32, 128, 1)."""
    # 2.1.1: we go through every PNG, make it gray, and scale pixels to 0-1.
    crops = []
    for name in sorted(os.listdir(folder)):
        if name.endswith(".png"):
            with Image.open(os.path.join(folder, name)) as picture:
                crops.append(np.array(picture.convert("L"), dtype="float32") / 255.0)
    # 2.1.2: we add the channel at the end, so shape is (count, 32, 128, 1).
    return np.expand_dims(np.array(crops), -1)


# 2.2: build the encoder (picture to hidden numbers)
def build_encoder():
    """Picture in, two lists of hidden numbers out: the middle (mean) and the spread (log variance)."""
    # 2.2.1: two conv layers make the picture smaller, 32 x 128 to 8 x 32.
    picture = keras.Input(shape=(32, 128, 1))
    x = layers.Conv2D(32, 3, strides=2, padding="same", activation="relu")(picture)  # 16 x 64
    x = layers.Conv2D(64, 3, strides=2, padding="same", activation="relu")(x)        # 8 x 32
    # 2.2.2: we flatten it and squeeze it into 32 middle numbers and 32 spread numbers.
    x = layers.Flatten()(x)
    x = layers.Dense(128, activation="relu")(x)
    mean = layers.Dense(LATENT_SIZE)(x)
    log_variance = layers.Dense(LATENT_SIZE)(x)
    return keras.Model(picture, [mean, log_variance])


# 2.3: build the decoder (hidden numbers to picture)
def build_decoder():
    """Hidden numbers in, a 32 x 128 picture out, with pixels from 0 to 1."""
    # 2.3.1: we grow the 32 numbers into a small 8 x 32 block, 64 channels deep.
    numbers = keras.Input(shape=(LATENT_SIZE,))
    x = layers.Dense(8 * 32 * 64, activation="relu")(numbers)
    x = layers.Reshape((8, 32, 64))(x)
    # 2.3.2: two transpose conv layers make it bigger again, back to 32 x 128.
    x = layers.Conv2DTranspose(64, 3, strides=2, padding="same", activation="relu")(x)  # 16 x 64
    x = layers.Conv2DTranspose(32, 3, strides=2, padding="same", activation="relu")(x)  # 32 x 128
    # 2.3.3: last layer make one gray picture, sigmoid keep pixels from 0 to 1.
    picture = layers.Conv2D(1, 3, padding="same", activation="sigmoid")(x)
    return keras.Model(numbers, picture)


# 2.4: the two losses
def vae_losses(batch):
    """The two scores the VAE learn from: rebuild loss and KL loss."""
    mean, log_variance = encoder(batch)

    # 2.4.1: encoder squeeze each picture, we pick hidden numbers near the middle
    # plus a bit of random noise, and decoder rebuild the picture from them.
    noise = tf.random.normal(tf.shape(mean))
    hidden = mean + tf.exp(0.5 * log_variance) * noise
    rebuilt = decoder(hidden)

    # 2.4.2: rebuild loss: how far each rebuilt picture is from the real one,
    # added up over all its pixels.
    pixel_loss = keras.losses.binary_crossentropy(batch, rebuilt)
    rebuild_loss = tf.reduce_mean(tf.reduce_sum(pixel_loss, axis=[1, 2]))

    # 2.4.3: KL loss: keep the hidden numbers close to normal bell curve,
    # so later we can turn random numbers into new pictures.
    kl = -0.5 * (1 + log_variance - tf.square(mean) - tf.exp(log_variance))
    kl_loss = tf.reduce_mean(tf.reduce_sum(kl, axis=1))
    return rebuild_loss, kl_loss


# 2.5: one train step
def train_step(batch):
    """One learning step on one batch of crops."""
    # 2.5.1: we get the two losses and add them, the tape remember the math.
    with tf.GradientTape() as tape:
        rebuild_loss, kl_loss = vae_losses(batch)
        loss = rebuild_loss + kl_loss
    # 2.5.2: we find the gradients and the optimizer change encoder and decoder weights a bit.
    weights = encoder.trainable_weights + decoder.trainable_weights
    gradients = tape.gradient(loss, weights)
    optimizer.apply_gradients(zip(gradients, weights))
    return float(rebuild_loss), float(kl_loss)


# 2.6: numbers to a gray picture
def to_picture(sample):
    """Turn one sample (numbers from 0 to 1) into grayscale picture."""
    pixels = np.round(sample * 255).astype(np.uint8)
    return Image.fromarray(pixels)


# -------------------------------------------------------------------
# Step 3: train the VAE, make 500 new pictures, save grid, decoder and settings
# -------------------------------------------------------------------
if __name__ == "__main__":
    # 3.1: we set the seed and load the training crops.
    keras.utils.set_random_seed(SEED)
    crops = load_crops(TRAIN_CROPS_DIR)
    print("Training crops:", len(crops))

    # 3.2: we build the two halves (encoder, decoder) and the Adam optimizer.
    encoder = build_encoder()
    decoder = build_decoder()
    optimizer = keras.optimizers.Adam(LEARNING_RATE)

    # 3.3: we train. Every epoch go through all crops once, in new random order,
    # and we print the losses on epoch 1 and every 10th epoch.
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

    # 3.4: we empty the samples folder, make 500 new pictures from random numbers,
    # and save them as PNGs.
    os.makedirs(SAMPLES_DIR, exist_ok=True)
    for old_file in os.listdir(SAMPLES_DIR):
        if old_file.endswith(".png"):
            os.remove(os.path.join(SAMPLES_DIR, old_file))
    random_numbers = np.random.normal(size=(NUMBER_OF_SAMPLES, LATENT_SIZE)).astype("float32")
    samples = decoder.predict(random_numbers, verbose=0)[:, :, :, 0]
    for number, sample in enumerate(samples):
        to_picture(sample).save(os.path.join(SAMPLES_DIR, "vae_" + str(number).zfill(3) + ".png"))
    print("Saved", NUMBER_OF_SAMPLES, "samples to", SAMPLES_DIR)

    # 3.5: we put first 32 samples in one grid picture for the slides.
    grid = Image.new("L", (128 * GRID_COLUMNS, 32 * GRID_ROWS))
    for number in range(GRID_COLUMNS * GRID_ROWS):
        column = number % GRID_COLUMNS
        row = number // GRID_COLUMNS
        grid.paste(to_picture(samples[number]), (column * 128, row * 32))
    grid.save(GRID_FILE)
    print("Saved the sample grid to", GRID_FILE)

    # 3.6: we save the decoder and the run settings (with final losses) in a json file.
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
