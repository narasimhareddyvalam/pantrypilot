"""vae_samples.py - GET /vae/samples, we make new date pictures with the VAE (PP-17).

What we do in this file:
  Step 1: settings: decoder file, how many pictures, and the empty decoder spot
  Step 2: load the VAE decoder first time it is needed (load_decoder)
  Step 3: turn decoder numbers into a grey picture (to_picture)
  Step 4: turn picture into PNG text for the page (to_data_url)
  Step 5: the GET /vae/samples route, make 8 pictures and send them (make_samples)

Scan tab shows 8 date pictures that VAE decoder makes right then.
Decoder is models/vae/vae_decoder.keras, saved by models/vae/train_vae.py.
Without that file app still starts, and /vae/samples says examples
aren't available, so page hides them.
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

# Step 1: settings: decoder file, how many pictures, and the empty decoder spot

# 1.1: decoder lives in models/vae, one folder up from backend/.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DECODER_FILE = os.path.join(BASE_DIR, "..", "models", "vae", "vae_decoder.keras")

# 1.2: page shows 8 pictures, in 4 rows of 2.
NUMBER_OF_SAMPLES = 8

# 1.3: decoder turns 32 hidden numbers into one picture (LATENT_SIZE in train_vae.py).
LATENT_SIZE = 32

# 1.4: the sentence page gets when there is no decoder
NOT_AVAILABLE = "Examples aren't available right now."

# 1.5: the blueprint that app.py adds to the app
vae_blueprint = Blueprint("vae", __name__)

# 1.6: we load decoder first time page asks for pictures, not when app starts,
# so app still starts on a computer without the file.
decoder = None

# 1.7: only one request at a time loads or uses decoder, so two phones opening
# page at same moment don't load it two times.
decoder_lock = threading.Lock()


# Step 2: load the VAE decoder first time it is needed (load_decoder)
def load_decoder():
    """Load decoder first time we need it, then keep it for next requests."""
    global decoder
    # 2.1: already loaded, just give it back
    if decoder is not None:
        return decoder
    # 2.2: no decoder file, so we send "not available" error
    if not os.path.exists(DECODER_FILE):
        raise PantryError(NOT_AVAILABLE, 500, "setup_error")
    # 2.3: load it from file and keep it
    decoder = keras.models.load_model(DECODER_FILE)
    return decoder


# Step 3: turn decoder numbers into a grey picture (to_picture)
def to_picture(sample):
    """Turn one sample (numbers 0 to 1) into grey picture, same as to_picture in train_vae.py."""
    # No contrast stretching, so pictures look same as the ones in models/vae/samples.
    pixels = np.round(sample * 255).astype(np.uint8)
    return Image.fromarray(pixels)


# Step 4: turn picture into PNG text for the page (to_data_url)
def to_data_url(picture):
    """Turn picture into PNG text that page can show in an img tag."""
    # 4.1: save picture as PNG in memory
    png_file = io.BytesIO()
    picture.save(png_file, format="PNG")
    # 4.2: make PNG into base64 text and put data url start on it
    png_text = base64.b64encode(png_file.getvalue()).decode("ascii")
    return "data:image/png;base64," + png_text


# Step 5: the GET /vae/samples route, make 8 pictures and send them (make_samples)
@vae_blueprint.get("/vae/samples")
def make_samples():
    """Make 8 new date pictures with decoder and send them to page."""
    # 5.1: pick 8 sets of 32 random numbers from normal bell curve,
    # same way train_vae.py makes its samples
    random_numbers = np.random.normal(size=(NUMBER_OF_SAMPLES, LATENT_SIZE)).astype("float32")

    # 5.2: decoder turns each set of numbers into a 32 x 128 picture
    with decoder_lock:
        samples = load_decoder().predict(random_numbers, verbose=0)[:, :, :, 0]

    # 5.3: send each picture as PNG text
    pictures = []
    for sample in samples:
        pictures.append(to_data_url(to_picture(sample)))
    return jsonify({"samples": pictures})
