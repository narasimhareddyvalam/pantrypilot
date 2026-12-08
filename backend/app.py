"""app.py - main backend file, it gives the phone page and all the API.

What we do in this file:
  Step 1: read settings from .env (host, port, debug, max photo size) and make the Flask app
  Step 2: turn every error into same JSON shape, so phone can show it
  Step 3: give the phone page at "/"
  Step 4: add the API parts (scan, assistant, VAE pictures, pantry) from their own files
  Step 5: start the app, print laptop and phone address

Page
  GET  /                              phone page with Scan, Pantry and Assistant tabs

API (JSON)
  POST /scans                         read date label from a photo (Narasimha)
  GET/POST /pantry/items              list all items or add one item (Yuhao)
  PATCH/DELETE /pantry/items/<id>     change or remove one item (Yuhao)
  POST /assistant                     ask the assistant a question (Sreeja)
  GET  /vae/samples                   make new date pictures with the VAE

Every error comes back like {"error": "<one polite sentence>", "code": "<code>"}.
Settings come from .env file (see .env.example).
"""

import os
import socket
import sys

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template
from werkzeug.exceptions import HTTPException
from werkzeug.serving import is_running_from_reloader

from errors import PantryError
from scan import scan_blueprint
from assistant import assistant_blueprint
from vae_samples import vae_blueprint
from inventory import inventory_blueprint

load_dotenv()

# ---------------------------------------------------------------------------
# Step 1: read settings from .env (host, port, debug, max photo size) and make the Flask app
# ---------------------------------------------------------------------------

# 1.1: host and port. 0.0.0.0 means "listen on every network", so phone on same Wi-Fi can open the app.
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "5001"))
# 1.2: debug mode shows code details when something breaks, so we keep it off unless .env turns it on.
DEBUG = os.getenv("DEBUG", "false").strip().lower() == "true"
# 1.3: max photo size. Phone photos are few MB, so anything bigger than this we refuse.
MAX_UPLOAD_MB = 10

# 1.4: make the Flask app and give it the max photo size.
# The phone page lives in the frontend folder, next to this backend folder:
# frontend/templates has index.html, frontend/static has app.js, style.css and icons.
app = Flask(__name__, static_folder="../frontend/static", template_folder="../frontend/templates")
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024

# ---------------------------------------------------------------------------
# Step 2: turn every error into same JSON shape, so phone can show it
# ---------------------------------------------------------------------------

# 2.1: Flask own errors, each one we turn into a code and a sentence user can read.
HTTP_ERRORS = {
    404: ("not_found", "We couldn't find that page."),
    405: ("invalid_input", "That action isn't allowed here."),
    413: ("too_large", f"That photo is too big. Please use a photo under {MAX_UPLOAD_MB} MB."),
    500: ("server_error", "Something went wrong on our side. Please try again."),
}


# 2.2: our own PantryError
@app.errorhandler(PantryError)
def handle_pantry_error(error):
    """Send PantryError back to phone as JSON, with its own status code."""
    return jsonify({"error": error.message, "code": error.code}), error.status


# 2.3: Flask own errors
@app.errorhandler(HTTPException)
def handle_http_error(error):
    """Send Flask own errors (wrong address, wrong method, file too big, crash) as same JSON."""
    # 2.3.1: if we know this error, take its code and sentence from the list
    if error.code in HTTP_ERRORS:
        code, message = HTTP_ERRORS[error.code]
    else:
        # 2.3.2: we don't know this error, so we use a general sentence
        code = "invalid_input"
        message = "That request didn't work. Please try again."
    # 2.3.3: send error back to phone
    return jsonify({"error": message, "code": code}), error.code


# ---------------------------------------------------------------------------
# Step 3: give the phone page at "/"
# ---------------------------------------------------------------------------

@app.get("/")
def home():
    """Give the phone page. Whole app is one page, app.js switch between the 3 tabs."""
    return render_template("index.html")


# ---------------------------------------------------------------------------
# Step 4: add the API parts (scan, assistant, VAE pictures, pantry) from their own files
# ---------------------------------------------------------------------------

# Each part of API lives in its own file as a Flask blueprint, here we add them to the app.
# 4.1: add the scan part
app.register_blueprint(scan_blueprint)
# 4.2: add the other blueprints. Yuhao and Sreeja register theirs here.
app.register_blueprint(assistant_blueprint)
app.register_blueprint(vae_blueprint)
app.register_blueprint(inventory_blueprint)


# ---------------------------------------------------------------------------
# Step 5: start the app, print laptop and phone address
# ---------------------------------------------------------------------------

# 5.1: find laptop address on the Wi-Fi
def find_lan_address():
    """Find laptop address on the Wi-Fi, so we can tell phone where to go."""
    # 5.1.1: connect a UDP socket. This sends nothing, it only makes computer pick
    # the network it uses for internet, then we can read laptop address on that network.
    connection = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        connection.connect(("8.8.8.8", 80))
        address = connection.getsockname()[0]
    except OSError:
        # 5.1.2: no network at all, so only this laptop can open the app
        address = "127.0.0.1"
    finally:
        # 5.1.3: close the socket and give back the address
        connection.close()
    return address


# 5.2: check the port is free
def port_is_free(port):
    """Check no other program use this port, so app can start on it."""
    # 5.2.1: make a test socket
    test_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # Flask server sets this option too, so a port this app just let go still counts as free.
    test_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    # 5.2.2: try to take the port. If it works, port is free.
    try:
        test_socket.bind(("0.0.0.0", port))
        return True
    except OSError:
        return False
    finally:
        test_socket.close()


# 5.3: run the app when we start this file
if __name__ == "__main__":
    # With DEBUG on, Flask starts this file second time so it can reload code
    # changes. That second start already owns the port, so we check port
    # and print addresses only first time.
    if not is_running_from_reloader():
        # 5.3.1: if another program already use the port, we say it plainly and stop,
        # not print addresses that would not work.
        if not port_is_free(PORT):
            print(f"Port {PORT} is already used by another program on this computer.")
            print("Stop that program, or set a different PORT in the .env file (for example PORT=5002), then start again.")
            sys.exit(1)

        # 5.3.2: print where to open the app, on laptop and on phone
        print(f"On this laptop: http://localhost:{PORT}")
        print(f"On your phone (same Wi-Fi): http://{find_lan_address()}:{PORT}")

    # 5.3.3: start the app
    app.run(host=HOST, port=PORT, debug=DEBUG)
