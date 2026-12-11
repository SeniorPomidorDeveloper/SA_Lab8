import base64
import hashlib
import hmac
import secrets


def ejabberd_scram(password):
    salt = secrets.token_bytes(16)
    iterations = 4096
    salted = hashlib.pbkdf2_hmac("sha1", password.encode("utf-8"), salt, iterations)
    client_key = hmac.digest(salted, b"Client Key", "sha1")
    stored_key = hashlib.sha1(client_key).digest()
    server_key = hmac.digest(salted, b"Server Key", "sha1")
    return {
        "stored_key": base64.b64encode(stored_key).decode("ascii"),
        "server_key": base64.b64encode(server_key).decode("ascii"),
        "salt": base64.b64encode(salt).decode("ascii"),
        "iterations": iterations,
    }


class FilterModule:
    def filters(self):
        return {"ejabberd_scram": ejabberd_scram}
