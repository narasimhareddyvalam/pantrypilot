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
