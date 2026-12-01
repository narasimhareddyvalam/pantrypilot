"""The pantry API: save, list, change and delete pantry items in a SQLite database.

GET    /pantry/items        list every item
POST   /pantry/items        add one item (answers 201 with the saved item)
PATCH  /pantry/items/<id>   change one item (answers with the changed item)
DELETE /pantry/items/<id>   remove one item (answers 204, with nothing in the body)

The database is one file, backend/pantry.db. It is made the first time the app starts.
"""

import datetime
import os
import sqlite3

from flask import Blueprint, jsonify, request

from errors import PantryError

# The database file sits next to this file, in the backend folder.
DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pantry.db")

# The same label types and name limit the phone page uses.
LABEL_TYPES = ["expiration", "best_before", "sell_by", "manufacturing", "other"]
MAX_NAME_LENGTH = 80

inventory_blueprint = Blueprint("inventory", __name__)


def init_db():
    """Make the items table if it isn't there yet."""
    connection = sqlite3.connect(DB_FILE)
    connection.execute(
        "CREATE TABLE IF NOT EXISTS items ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "productName TEXT NOT NULL, "
        "labelType TEXT, "
        "date TEXT, "
        "createdAt TEXT DEFAULT CURRENT_TIMESTAMP)"
    )
    connection.commit()
    connection.close()


def row_to_item(row):
    """Turn one database row into the item the phone page uses."""
    return {"id": row[0], "productName": row[1], "labelType": row[2], "date": row[3]}


def check_item(item):
    """Make sure an item has a name, a known label type (or none) and a real date (or none)."""
    if not isinstance(item, dict):
        raise PantryError("Please send the item details.")

    # Step 1: The product name is needed, and it can't be too long.
    name = item.get("productName")
    if not isinstance(name, str) or name.strip() == "":
        raise PantryError("Please add the product name.")
    name = name.strip()
    if len(name) > MAX_NAME_LENGTH:
        raise PantryError("The product name can be at most 80 characters.")

    # Step 2: The label type is one from the list, or none (null).
    label_type = item.get("labelType")
    if label_type is not None and label_type not in LABEL_TYPES:
        raise PantryError("Please choose a label type from the list.")

    # Step 3: The date is a real YYYY-MM-DD date, or none (null).
    date = item.get("date")
    if date is not None:
        if not isinstance(date, str) or len(date) != 10:
            raise PantryError("Date must look like 2027-01-05.")
        try:
            datetime.datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise PantryError("Date must look like 2027-01-05.")

    return {"productName": name, "labelType": label_type, "date": date}


def find_row(connection, item_id):
    """Get one item's row, or say it isn't there."""
    row = connection.execute(
        "SELECT id, productName, labelType, date FROM items WHERE id = ?", (item_id,)
    ).fetchone()
    if row is None:
        connection.close()
        raise PantryError("That item isn't in your pantry anymore.", 404, "not_found")
    return row


@inventory_blueprint.get("/pantry/items")
def list_items():
    connection = sqlite3.connect(DB_FILE)
    rows = connection.execute("SELECT id, productName, labelType, date FROM items ORDER BY id").fetchall()
    connection.close()
    items = []
    for row in rows:
        items.append(row_to_item(row))
    return jsonify(items)


@inventory_blueprint.post("/pantry/items")
def add_item():
    # Step 1: Read what the phone sent and check it.
    item = check_item(request.get_json(silent=True))

    # Step 2: Save it in the database.
    connection = sqlite3.connect(DB_FILE)
    cursor = connection.execute(
        "INSERT INTO items (productName, labelType, date) VALUES (?, ?, ?)",
        (item["productName"], item["labelType"], item["date"]),
    )
    connection.commit()
    item["id"] = cursor.lastrowid
    connection.close()

    # Step 3: Send the saved item back, with its new id.
    return jsonify(item), 201


@inventory_blueprint.patch("/pantry/items/<int:item_id>")
def change_item(item_id):
    changes = request.get_json(silent=True)
    if not isinstance(changes, dict):
        raise PantryError("Please send the item details.")

    # Step 1: Start from the saved item and change only the fields that were sent.
    # A field sent as null is cleared.
    connection = sqlite3.connect(DB_FILE)
    item = row_to_item(find_row(connection, item_id))
    for field in ["productName", "labelType", "date"]:
        if field in changes:
            item[field] = changes[field]

    # Step 2: Check the changed item, then save it.
    try:
        checked = check_item(item)
    except PantryError:
        connection.close()
        raise
    connection.execute(
        "UPDATE items SET productName = ?, labelType = ?, date = ? WHERE id = ?",
        (checked["productName"], checked["labelType"], checked["date"], item_id),
    )
    connection.commit()
    connection.close()

    checked["id"] = item_id
    return jsonify(checked)


@inventory_blueprint.delete("/pantry/items/<int:item_id>")
def delete_item(item_id):
    connection = sqlite3.connect(DB_FILE)
    find_row(connection, item_id)
    connection.execute("DELETE FROM items WHERE id = ?", (item_id,))
    connection.commit()
    connection.close()
    return "", 204


# The table is made when the app starts.
init_db()
