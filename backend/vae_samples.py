"""GET /vae/samples - make new date pictures with the VAE (PP-17).

The Scan tab shows 8 date pictures that the VAE's decoder makes on the spot.
The decoder is models/vae/vae_decoder.keras, saved by models/vae/train_vae.py.
Without that file the app still starts, and this endpoint says the examples
aren't available, so the page hides them.
"""

import base64
import io
import os
import threading

import keras
import numpy as np
from flask import Blueprint, jsonify
from PIL import Image

from errors import PantryError

# The decoder lives in models/vae, one folder up from backend/.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DECODER_FILE = os.path.join(BASE_DIR, "..", "models", "vae", "vae_decoder.keras")

# The page shows 8 pictures, in 4 rows of 2.
NUMBER_OF_SAMPLES = 8

# The decoder turns 32 hidden numbers into one picture (LATENT_SIZE in train_vae.py).
LATENT_SIZE = 32

NOT_AVAILABLE = "Example labels aren't available on this computer."

vae_blueprint = Blueprint("vae", __name__)

# The decoder is loaded the first time the page asks for pictures, not when
# the app starts, so the app still starts on a computer without the file.
decoder = None

# Only one request at a time loads or uses the decoder, so two phones opening
# the page at the same moment don't load it twice.
decoder_lock = threading.Lock()


def load_decoder():
    """Load the decoder the first time it is needed, then keep it for the next requests."""
    global decoder
    if decoder is not None:
        return decoder
    if not os.path.exists(DECODER_FILE):
        raise PantryError(NOT_AVAILABLE, 500, "setup_error")
    decoder = keras.models.load_model(DECODER_FILE)
    return decoder


def to_picture(sample):
    """Turn one sample (numbers from 0 to 1) into a grayscale picture, like to_picture in train_vae.py."""
    # No contrast stretching, so the pictures look the same as the ones in models/vae/samples.
    pixels = np.round(sample * 255).astype(np.uint8)
    return Image.fromarray(pixels)


def to_data_url(picture):
    """Turn a picture into PNG text that the page can show in an img tag."""
    png_file = io.BytesIO()
    picture.save(png_file, format="PNG")
    png_text = base64.b64encode(png_file.getvalue()).decode("ascii")
    return "data:image/png;base64," + png_text


@vae_blueprint.get("/vae/samples")
def make_samples():
    # Step 1: Pick 8 sets of 32 random numbers from a normal bell curve, the
    # same way train_vae.py makes its samples.
    random_numbers = np.random.normal(size=(NUMBER_OF_SAMPLES, LATENT_SIZE)).astype("float32")

    # Step 2: The decoder turns each set of numbers into a 32 x 128 picture.
    with decoder_lock:
        samples = load_decoder().predict(random_numbers, verbose=0)[:, :, :, 0]

    # Step 3: Send each picture as PNG text.
    pictures = []
    for sample in samples:
        pictures.append(to_data_url(to_picture(sample)))
    return jsonify({"samples": pictures})
