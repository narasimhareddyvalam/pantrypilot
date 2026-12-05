"""inventory.py - the pantry API, we save, list, change and delete pantry items in SQLite.

What we do in this file:
  Step 1: settings: database file, label types and name limit
  Step 2: make the items table if it is not there (init_db)
  Step 3: small helpers: turn a row into an item, check item from phone, find one row
  Step 4: list all items (GET)
  Step 5: add one item (POST)
  Step 6: change one item (PATCH)
  Step 7: delete one item (DELETE)
  Step 8: make the table when the app starts

GET    /pantry/items        list every item
POST   /pantry/items        add one item (answer is 201 with the saved item)
PATCH  /pantry/items/<id>   change one item (answer is the changed item)
DELETE /pantry/items/<id>   remove one item (answer is 204, nothing in the body)

Database is one file, backend/pantry.db. We make it first time the app starts.
"""

import datetime
import os
import sqlite3

from flask import Blueprint, jsonify, request

from errors import PantryError

# Step 1: settings: database file, label types and name limit

# 1.1: database file sits next to this file, in backend folder.
DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pantry.db")

# 1.2: same label types and name limit that phone page uses.
LABEL_TYPES = ["expiration", "best_before", "sell_by", "manufacturing", "other"]
MAX_NAME_LENGTH = 80

# 1.3: the blueprint that app.py adds to the app
inventory_blueprint = Blueprint("inventory", __name__)


# Step 2: make the items table if it is not there (init_db)
def init_db():
    """Make the items table if it is not there yet."""
    # 2.1: open the database file
    connection = sqlite3.connect(DB_FILE)
    # 2.2: make the table with id, name, label type, date and time it was made
    connection.execute(
        "CREATE TABLE IF NOT EXISTS items ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "productName TEXT NOT NULL, "
        "labelType TEXT, "
        "date TEXT, "
        "createdAt TEXT DEFAULT CURRENT_TIMESTAMP)"
    )
    # 2.3: save and close
    connection.commit()
    connection.close()


# Step 3: small helpers: turn a row into an item, check item from phone, find one row

# 3.1: turn a row into an item
def row_to_item(row):
    """Turn one database row into item that phone page uses."""
    return {"id": row[0], "productName": row[1], "labelType": row[2], "date": row[3]}


# 3.2: check item from phone
def check_item(item):
    """Check item from phone is ok: has name, known label type (or none), real date (or none)."""
    # 3.2.1: item must be a dict, not something else
    if not isinstance(item, dict):
        raise PantryError("Please send the item details.")

    # 3.2.2: product name must be there and not too long
    name = item.get("productName")
    if not isinstance(name, str) or name.strip() == "":
        raise PantryError("Please add the product name.")
    name = name.strip()
    if len(name) > MAX_NAME_LENGTH:
        raise PantryError("The product name can be at most 80 characters.")

    # 3.2.3: label type must be one from the list, or none (null)
    label_type = item.get("labelType")
    if label_type is not None and label_type not in LABEL_TYPES:
        raise PantryError("Please choose a label type from the list.")

    # 3.2.4: date must be real YYYY-MM-DD date, or none (null) for unknown date
    date = item.get("date")
    if date is not None:
        if not isinstance(date, str) or len(date) != 10:
            raise PantryError("Date must look like 2027-01-05.")
        try:
            datetime.datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise PantryError("Date must look like 2027-01-05.")

    # 3.2.5: give back the clean item
    return {"productName": name, "labelType": label_type, "date": date}


# 3.3: find one row
def find_row(connection, item_id):
    """Get row of one item, or say it is not there."""
    # 3.3.1: look for the item by its id
    row = connection.execute(
        "SELECT id, productName, labelType, date FROM items WHERE id = ?", (item_id,)
    ).fetchone()
    # 3.3.2: no row, so we close and send "not found" error
    if row is None:
        connection.close()
        raise PantryError("That item isn't in your pantry anymore.", 404, "not_found")
    return row


# Step 4: list all items (GET)
@inventory_blueprint.get("/pantry/items")
def list_items():
    """Give phone all pantry items, in order they were added."""
    # 4.1: read all rows from database
    connection = sqlite3.connect(DB_FILE)
    rows = connection.execute("SELECT id, productName, labelType, date FROM items ORDER BY id").fetchall()
    connection.close()
    # 4.2: turn each row into item and send the list
    items = []
    for row in rows:
        items.append(row_to_item(row))
    return jsonify(items)


# Step 5: add one item (POST)
@inventory_blueprint.post("/pantry/items")
def add_item():
    """Add one new item to pantry."""
    # 5.1: read what phone sent and check it
    item = check_item(request.get_json(silent=True))

    # 5.2: save it in database
    connection = sqlite3.connect(DB_FILE)
    cursor = connection.execute(
        "INSERT INTO items (productName, labelType, date) VALUES (?, ?, ?)",
        (item["productName"], item["labelType"], item["date"]),
    )
    connection.commit()
    item["id"] = cursor.lastrowid
    connection.close()

    # 5.3: send saved item back, with its new id
    return jsonify(item), 201


# Step 6: change one item (PATCH)
@inventory_blueprint.patch("/pantry/items/<int:item_id>")
def change_item(item_id):
    """Change one item, only the fields phone sent."""
    # 6.1: read what phone sent, it must be a dict
    changes = request.get_json(silent=True)
    if not isinstance(changes, dict):
        raise PantryError("Please send the item details.")

    # 6.2: start from saved item and change only fields that were sent.
    # A field sent as null, we clear it.
    connection = sqlite3.connect(DB_FILE)
    item = row_to_item(find_row(connection, item_id))
    for field in ["productName", "labelType", "date"]:
        if field in changes:
            item[field] = changes[field]

    # 6.3: check changed item, if bad we close database and send the error
    try:
        checked = check_item(item)
    except PantryError:
        connection.close()
        raise
    # 6.4: save the changed item
    connection.execute(
        "UPDATE items SET productName = ?, labelType = ?, date = ? WHERE id = ?",
        (checked["productName"], checked["labelType"], checked["date"], item_id),
    )
    connection.commit()
    connection.close()

    # 6.5: send changed item back with its id
    checked["id"] = item_id
    return jsonify(checked)


# Step 7: delete one item (DELETE)
@inventory_blueprint.delete("/pantry/items/<int:item_id>")
def delete_item(item_id):
    """Remove one item from pantry."""
    # 7.1: check item is there (if not, find_row sends "not found")
    connection = sqlite3.connect(DB_FILE)
    find_row(connection, item_id)
    # 7.2: delete it and send back empty answer (204)
    connection.execute("DELETE FROM items WHERE id = ?", (item_id,))
    connection.commit()
    connection.close()
    return "", 204


# Step 8: make the table when the app starts
init_db()
