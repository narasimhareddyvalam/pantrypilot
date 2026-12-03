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
HISTORY_FILE = os.path.join(GAN_DIR, "training_history.json")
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

def train_gan(generator, discriminator, crops):
    """Train the GAN for one epoch on the given crops."""
    indices = np.random.permutation(len(crops))
    crops = crops[indices]
    d_losses = []
    g_losses = []
    for i in range(0, len(crops), BATCH_SIZE):
        batch = crops[i:i + BATCH_SIZE]
        d_loss = train_discriminator(generator, discriminator, batch)
        g_loss = train_generator(generator, discriminator, len(batch))
        d_losses.append(d_loss.numpy())
        g_losses.append(g_loss.numpy())
    return np.mean(d_losses), np.mean(g_losses)

def train_all_epochs(generator, discriminator, crops):
    """Train the GAN for the specified number of epochs."""
    history = {"d_loss": [], "g_loss": []}
    for epoch in range(1, EPOCHS + 1):
        d_loss, g_loss = train_gan(generator, discriminator, crops)
        history["d_loss"].append(float(d_loss))
        history["g_loss"].append(float(g_loss))
        print(f"Epoch {epoch}/{EPOCHS} - Discriminator Loss: {d_loss:.4f}, Generator Loss: {g_loss:.4f}")
    return history

def generate_samples(generator):
    """Generate and save synthetic date crop images."""
    os.makedirs(SAMPLES_DIR, exist_ok=True)
    noise = tf.random.normal((NUMBER_OF_SAMPLES, LATENT_SIZE))
    generated_images = generator(noise)

    for i in range(NUMBER_OF_SAMPLES):
        img_array = (generated_images[i].numpy() * 255).astype(np.uint8).squeeze()
        img = Image.fromarray(img_array, mode='L')
        img.save(os.path.join(SAMPLES_DIR, f"sample_{i:03d}.png"))

def generate_sample_grid():
    """Create a grid of generated date crop images."""

    grid_image = Image.new('L', (128 * GRID_COLUMNS, 32 * GRID_ROWS))

    for i in range(GRID_ROWS):
        for j in range(GRID_COLUMNS):
            idx = i * GRID_COLUMNS + j
            with Image.open(os.path.join(SAMPLES_DIR, f"sample_{idx:03d}.png")) as img:
              grid_image.paste(img, (j * 128, i * 32))

    grid_image.save(GRID_FILE)
    print(f"Sample grid saved to {GRID_FILE}")

def save_run_settings(crops):
    """Save the GAN experiment settings for reproducibility."""
    settings = {
        "SEED": SEED,
        "LATENT_SIZE": LATENT_SIZE,
        "EPOCHS": EPOCHS,
        "BATCH_SIZE": BATCH_SIZE,
        "LEARNING_RATE": LEARNING_RATE,
        "MODEL": "GAN",
        "BETA_1": 0.5,
        "BETA_2": 0.999,
        "TRAINING_CROPS": len(crops),
        "TENSORFLOW_VERSION": tf.__version__,
        "KERAS_VERSION": keras.__version__,
        "NUMBER_OF_SAMPLES": NUMBER_OF_SAMPLES,
        "GRID_COLUMNS": GRID_COLUMNS,
        "GRID_ROWS": GRID_ROWS,
        "CROPS_SHAPE": crops.shape,
        "CROPS_MIN_MAX_MEAN_STD": {
            "min": float(crops.min()),
            "max": float(crops.max()),
            "mean": float(crops.mean()),
            "std": float(crops.std())
        }
    }
    with open(SETTINGS_FILE, 'w', encoding='utf-8') as f:
        json.dump(settings, f, indent=4)
    print(f"Run settings saved to {SETTINGS_FILE}")

if __name__ == "__main__":
    keras.utils.set_random_seed(SEED)

    crops = load_crops(TRAIN_CROPS_DIR)
    print(f"Loaded {len(crops)} training crops from {TRAIN_CROPS_DIR}.")
    print(f"Shape of crops: {crops.shape}.")
    print(f"Min and max pixel values: {crops.min()} and {crops.max()}.")
    print(f"Mean and standard deviation of pixel values: {crops.mean()} and {crops.std()}.")

    generator = build_generator()
    generator.summary()

    discriminator = build_discriminator()
    discriminator.summary()

    history = train_all_epochs(generator, discriminator, crops)
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=4)
    generator.save(GENERATOR_FILE)
    print(f"Generator saved to {GENERATOR_FILE}")
    generate_samples(generator)
    generate_sample_grid()
    save_run_settings(crops)
    print("Training completed.")