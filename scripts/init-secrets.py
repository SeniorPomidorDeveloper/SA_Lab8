import argparse
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile


def scram_verifier(password):
    salt = secrets.token_bytes(16)
    iterations = 4096
    salted = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    client_key = hmac.digest(salted, b"Client Key", "sha256")
    stored_key = hashlib.sha256(client_key).digest()
    server_key = hmac.digest(salted, b"Server Key", "sha256")

    def encode(data):
        return base64.b64encode(data).decode("ascii")

    return f"SCRAM-SHA-256${iterations}:{encode(salt)}${encode(stored_key)}:{encode(server_key)}"


def find_openssl():
    override = os.environ.get("LAB8_OPENSSL")
    executable = shutil.which(override or "openssl")
    if executable:
        return executable
    if override is None:
        for candidate in sorted(Path("/nix/store").glob("*-openssl-*-bin/bin/openssl")):
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return str(candidate)
    raise SystemExit("OpenSSL is unavailable. Add openssl to PATH or set LAB8_OPENSSL to its executable.")


def issue_certificate(work, node, openssl):
    hostname = f"{node}.lab.test"
    key = work / f"{node}.key"
    request = work / f"{node}.csr"
    certificate = work / f"{node}.crt"
    extensions = work / f"{node}.ext"
    extensions.write_text(
        f"subjectAltName=DNS:chat.lab.test,DNS:{hostname}\n"
        "basicConstraints=critical,CA:FALSE\n"
        "keyUsage=critical,digitalSignature,keyEncipherment\n"
        "extendedKeyUsage=serverAuth\n"
    )
    subprocess.run(
        [openssl, "req", "-new", "-newkey", "rsa:2048", "-nodes", "-sha256",
         "-keyout", key, "-out", request, "-subj", f"/CN={hostname}"],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )
    subprocess.run(
        [openssl, "x509", "-req", "-in", request, "-CA", work / "lab-ca.crt",
         "-CAkey", work / "ca.key", "-CAcreateserial", "-out", certificate,
         "-days", "365", "-sha256", "-extfile", extensions],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )
    return certificate.read_text() + key.read_text()


def main():
    parser = argparse.ArgumentParser(description="Initialize the lab Vault and TLS certificates.")
    parser.add_argument("--ensure", action="store_true", help="Reuse an existing complete Vault.")
    options = parser.parse_args()
    directory = Path(os.environ.get("LAB8_SECRETS_DIR", "~/.config/lab8-xmpp")).expanduser().resolve()
    secret_files = ("vault-password", "vault.yml", "lab-ca.crt")
    if directory.exists():
        missing = [name for name in secret_files if not (directory / name).is_file()]
        if missing:
            raise SystemExit(f"Incomplete Vault in {directory}. Restore: {', '.join(missing)}.")
        if options.ensure:
            return
        raise SystemExit(f"{directory} already exists. Existing secrets were preserved.")

    openssl = find_openssl()
    if shutil.which("ansible-vault") is None:
        raise SystemExit("Install ansible-vault and add it to PATH.")

    os.umask(0o077)
    directory.parent.mkdir(parents=True, exist_ok=True)
    try:
        directory.mkdir(mode=0o700)
    except FileExistsError:
        raise SystemExit(f"{directory} already exists. Existing secrets were preserved.") from None

    try:
        with tempfile.TemporaryDirectory(dir=directory) as staging:
            work = Path(staging)
            subprocess.run(
                [openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-sha256",
                 "-days", "730", "-subj", "/CN=Lab 8 XMPP CA",
                 "-addext", "basicConstraints=critical,CA:TRUE,pathlen:0",
                 "-addext", "keyUsage=critical,keyCertSign,cRLSign",
                 "-keyout", work / "ca.key", "-out", work / "lab-ca.crt"],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
            )
            password = secrets.token_urlsafe(32)
            values = {
                "vault_postgresql_password": password,
                "vault_postgresql_verifier": scram_verifier(password),
                "vault_erlang_cookie": secrets.token_hex(32),
                "vault_xmpp_passwords": {name: secrets.token_urlsafe(24) for name in ("alice", "bob")},
                "vault_tls": {
                    node: issue_certificate(work, node, openssl)
                    for node in ("xmpp-01", "xmpp-02")
                },
            }
            password_file = work / "vault-password"
            password_file.write_text(secrets.token_urlsafe(48) + "\n")
            subprocess.run(
                ["ansible-vault", "encrypt", "--vault-password-file", password_file,
                 "--output", work / "vault.yml", "-"],
                input=json.dumps(values), text=True, check=True,
            )
            for name in secret_files:
                (work / name).rename(directory / name)
    except (OSError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Failed to initialize secrets in {directory}: {error}") from None

    print(f"Vault and public CA certificate created in {directory}.")


if __name__ == "__main__":
    main()
