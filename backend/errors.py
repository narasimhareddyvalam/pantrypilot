"""errors.py - the one error type that every part of PantryPilot raises.

What we do in this file:
  Step 1: make PantryError, an error with a short polite sentence for the user

When something goes wrong because of user input or a service the app uses,
the code raises PantryError with a short polite sentence. app.py turns it into JSON
like {"error": "...", "code": "..."} so phone page can show the sentence.
"""


# Step 1: make PantryError, an error with a short polite sentence for the user
class PantryError(Exception):
    """Error with a message that is safe to show to user."""

    def __init__(self, message, status=400, code="invalid_input"):
        """Keep the message, the status and the code inside the error."""
        super().__init__(message)
        # The sentence user will read.
        self.message = message
        # The HTTP status code, like 400 for bad input or 404 for not found.
        self.status = status
        # A short word the page can check, like "invalid_input" or "try_again".
        self.code = code
