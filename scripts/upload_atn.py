"""Submits an .xpi file as a new listed version to addons.thunderbird.net.

Usage: ATN_API_KEY=... ATN_API_SECRET=... upload_atn.py <file.xpi>
API documentation: https://github.com/thundernest/addons-server/blob/master/docs/topics/api/signing.rst
"""

import base64
import hashlib
import hmac
import json
import os
import pathlib
import sys
import time
import urllib.error
import urllib.request
import uuid
import zipfile

API_URL = os.environ.get("ATN_API_URL", "https://addons.thunderbird.net/api/v4")
VALIDATION_TIMEOUT = 600


def encode(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=")


def create_token():
    """Every request needs its own token."""
    now = int(time.time())
    claims = {"iss": os.environ["ATN_API_KEY"], "jti": uuid.uuid4().hex, "iat": now, "exp": now + 240}
    parts = [encode(json.dumps(part).encode()) for part in ({"alg": "HS256", "typ": "JWT"}, claims)]
    unsigned = b".".join(parts)
    signature = hmac.new(os.environ["ATN_API_SECRET"].encode(), unsigned, hashlib.sha256).digest()
    return (unsigned + b"." + encode(signature)).decode()


def request(url, method="GET", body=None, headers=None):
    headers = {"Authorization": f"JWT {create_token()}", **(headers or {})}
    with urllib.request.urlopen(urllib.request.Request(url, body, headers, method=method), timeout=120) as response:
        return json.load(response)


def upload(url, path):
    boundary = uuid.uuid4().hex
    body = b"".join(
        [
            f'--{boundary}\r\nContent-Disposition: form-data; name="channel"\r\n\r\nlisted\r\n'.encode(),
            f'--{boundary}\r\nContent-Disposition: form-data; name="upload"; filename="{path.name}"\r\n'.encode(),
            b"Content-Type: application/x-xpinstall\r\n\r\n",
            path.read_bytes(),
            f"\r\n--{boundary}--\r\n".encode(),
        ]
    )
    try:
        request(url, "PUT", body, {"Content-Type": f"multipart/form-data; boundary={boundary}"})
    except urllib.error.HTTPError as error:
        if error.code != 409:
            raise
        print("This version was already uploaded, checking its validation result")


def main():
    path = pathlib.Path(sys.argv[1])
    with zipfile.ZipFile(path) as addon:
        manifest = json.loads(addon.read("manifest.json"))
    gecko = (manifest.get("browser_specific_settings") or manifest["applications"])["gecko"]
    url = f"{API_URL}/addons/{gecko['id']}/versions/{manifest['version']}/"

    try:
        upload(url, path)
        deadline = time.monotonic() + VALIDATION_TIMEOUT
        while not (status := request(url))["processed"]:
            if time.monotonic() > deadline:
                sys.exit("Timeout while waiting for the validation")
            time.sleep(10)
    except urllib.error.HTTPError as error:
        sys.exit(f"HTTP {error.code}: {error.read().decode(errors='replace')}")

    if not status["valid"]:
        sys.exit(f"Validation failed: {status.get('validation_url')}")
    print(f"Submitted version {manifest['version']} to addons.thunderbird.net")


if __name__ == "__main__":
    main()
