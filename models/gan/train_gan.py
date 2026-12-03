import json
import numbers
import os

import keras
import numpy as np
import tensorflow as tf
from keras import layers
from PIL import Image

# -------------------------------------------------------------------
# SETTINGS
# -------------------------------------------------------------------
GAN_DIR = os.path.dirname(os.path.abspath(__file__))
TRAIN_CROPS_DIR = os.path.join(GAN_DIR, "..","vae","data", "crops", "train")
# The samples are kept in Git , so anyone can measure the same pictures.
SAMPLES_DIR = os.path.join(GAN_DIR, "samples")

GENERATOR_FILE = os.path.join(GAN_DIR, "gan_generator.keras")
GRID_FILE = os.path.join(GAN_DIR, "sample_grid.png")
SETTINGS_FILE = os.path.join(GAN_DIR, "run_settings.json")

SEED = 0                 # same seed, same results on the same computer
LATENT_SIZE = 32         # how many hidden numbers describe one picture
EPOCHS = 100             # rounds over all the training crops, set before training
BATCH_SIZE = 32
LEARNING_RATE = 0.0002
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

def build_generator():
    """Hidden numbers in, a 32 x 128 picture out, with pixels from 0 to 1."""
    noise = keras.Input(shape=(LATENT_SIZE,))
    x = layers.Dense(8 * 32 * 64, activation="relu")(noise)
    x = layers.Reshape((8, 32, 64))(x)
    x = layers.Conv2DTranspose(64, 3, strides=2, padding="same", activation="relu")(x)  # 16 x 64
    x = layers.Conv2DTranspose(32, 3, strides=2, padding="same", activation="relu")(x)  # 32 x 128
    picture = layers.Conv2D(1, 3, padding="same", activation="sigmoid")(x)
    return keras.Model(noise, picture)

def build_discriminator():
    """Input a 32 x 128 picture, output a single number: the probability that the picture is real."""
    picture = keras.Input(shape=(32, 128, 1))
    x = layers.Conv2D(32, 3, strides=2, padding="same")(picture)
    x = layers.LeakyReLU(negative_slope=0.2)(x)
    x = layers.Conv2D(64, 3, strides=2, padding="same")(x)
    x = layers.LeakyReLU(negative_slope=0.2)(x)
    x = layers.Flatten()(x)
    probability = layers.Dense(1, activation="sigmoid")(x)
    return keras.Model(picture, probability)

cross_entropy = keras.losses.BinaryCrossentropy(from_logits=False)

def discriminator_loss(real_output, fake_output):
    real_loss = cross_entropy(tf.ones_like(real_output), real_output)
    fake_loss = cross_entropy(tf.zeros_like(fake_output), fake_output)
    return real_loss + fake_loss

def generator_loss(fake_output):
    return cross_entropy(tf.ones_like(fake_output), fake_output)

generator_optimizer = keras.optimizers.Adam(
    learning_rate=LEARNING_RATE,
    beta_1=0.5,
    beta_2=0.999
)

discriminator_optimizer = keras.optimizers.Adam(
    learning_rate=LEARNING_RATE,
    beta_1=0.5,
    beta_2=0.999
)

def train_discriminator(generator, discriminator, real_images):
    """Train the discriminator on a batch of real and fake images."""
    noise = tf.random.normal((tf.shape(real_images)[0], LATENT_SIZE))
    fake_images = generator(noise)

    with tf.GradientTape() as tape:
        real_output = discriminator(real_images)
        fake_output = discriminator(fake_images)
        loss = discriminator_loss(real_output, fake_output)

    gradients = tape.gradient(loss, discriminator.trainable_variables)
    discriminator_optimizer.apply_gradients(zip(gradients, discriminator.trainable_variables))
    return loss

def train_generator(generator, discriminator, batch_size):
    """Train the generator to fool the discriminator."""
    noise = tf.random.normal((batch_size, LATENT_SIZE))

    with tf.GradientTape() as tape:
        fake_images = generator(noise)
        fake_output = discriminator(fake_images)
        loss = generator_loss(fake_output)

    gradients = tape.gradient(loss, generator.trainable_variables)
    generator_optimizer.apply_gradients(zip(gradients, generator.trainable_variables))
    return loss

if __name__ == "__main__":
    crops = load_crops(TRAIN_CROPS_DIR)
    print(f"Loaded {len(crops)} training crops from {TRAIN_CROPS_DIR}.")
    print(f"Shape of crops: {crops.shape}.")
    print(f"Min and max pixel values: {crops.min()} and {crops.max()}.")
    print(f"Mean and standard deviation of pixel values: {crops.mean()} and {crops.std()}.")
    generator = build_generator()
    generator.summary()
    noise = tf.random.normal((1, LATENT_SIZE))
    generated_image = generator(noise)
    print(f"Generator output shape: {generated_image.shape}.")

    discriminator = build_discriminator()
    discriminator.summary()

    real_score = discriminator(crops[:1])
    fake_score = discriminator(generated_image)

    print(f"Real image score: {real_score.numpy()}")
    print(f"Fake image score: {fake_score.numpy()}")

    d_loss = discriminator_loss(real_score, fake_score)
    g_loss = generator_loss(fake_score)

    print(f"Discriminator loss: {d_loss.numpy()}")
    print(f"Generator loss: {g_loss.numpy()}")

    d_weights_before = discriminator.get_weights()
    g_weights_before = generator.get_weights()

    d_loss = train_discriminator(
        generator, discriminator, crops[:BATCH_SIZE]
    )

    d_weights_after = discriminator.get_weights()
    g_weights_after = generator.get_weights()

    d_changed = any(
        not np.array_equal(a, b)
        for a, b in zip(d_weights_before, d_weights_after)
    )

    g_changed = any(
        not np.array_equal(a, b)
        for a, b in zip(g_weights_before, g_weights_after)
    )

    print(f"Discriminator training loss: {d_loss.numpy()}")
    print(f"Discriminator weights changed: {d_changed}")
    print(f"Generator weights changed: {g_changed}")

    g_weights_before = generator.get_weights()
    d_weights_before = discriminator.get_weights()

    g_loss = train_generator(
        generator, discriminator, BATCH_SIZE
    )

    g_weights_after = generator.get_weights()
    d_weights_after = discriminator.get_weights()

    g_changed = any(
        not np.array_equal(a, b)
        for a, b in zip(g_weights_before, g_weights_after)
    )

    d_changed = any(
        not np.array_equal(a, b)
        for a, b in zip(d_weights_before, d_weights_after)
    )

    print(f"Generator training loss: {g_loss.numpy()}")
    print(f"Generator weights changed: {g_changed}")
    print(f"Discriminator weights changed: {d_changed}")