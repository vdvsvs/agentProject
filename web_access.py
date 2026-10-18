"""Optional per-user document scopes and minimal operation audit for the web app."""

import base64
import binascii
import hashlib
import hmac
import json
import os
import re
import threading
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from knowledge_agent import read_markdown_directory


def allowed_host(host, public_origin):
    try:
        parsed = urlsplit("http://" + host)
        # Access through a custom domain requires an explicitly configured TLS origin.
        return (parsed.username is None and parsed.password is None
                and not parsed.path and not parsed.query and not parsed.fragment
                and (parsed.hostname in {"localhost", "127.0.0.1", "::1"}
                     or bool(public_origin) and parsed.netloc == urlsplit(public_origin).netloc))
    except ValueError:
        return False


def password_hash(password):
    if not 12 <= len(password) <= 1024:
        raise ValueError("Use a password between 12 and 1024 characters")
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password, encoded):
    _, salt, expected = encoded.split("$")
    actual = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1)
    return hmac.compare_digest(actual.hex(), expected)


class Workspace:
    def __init__(self, root, tools, allow_remote=True):
        self.root = root
        self.tools = tools
        self.allow_remote = allow_remote
        self.documents = {str(item["path"]): str(item["content"])
                          for item in read_markdown_directory(root)}
        self.counts = Counter(str(chunk["path"]) for chunk in tools.chunks)


class WebAccess:
    def __init__(self, root, config_file, tool_factory, audit_file):
        config = json.loads(Path(config_file).read_text(encoding="utf-8"))
        if not isinstance(config, dict) or set(config) != {"users"}:
            raise ValueError("Access file must contain a users object")
        self.users = config["users"]
        if not isinstance(self.users, dict) or not self.users:
            raise ValueError("Configure at least one user")
        self.scopes = {}
        for name, record in self.users.items():
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name):
                raise ValueError("Invalid access username")
            if not isinstance(record, dict) or set(record) != {"password_hash", "docs", "allow_remote"}:
                raise ValueError("Each user needs password_hash, docs, and allow_remote")
            if not isinstance(record["password_hash"], str) or not re.fullmatch(
                r"scrypt\$[a-f0-9]{32}\$[a-f0-9]{128}", record["password_hash"]
            ):
                raise ValueError("Invalid scrypt password hash")
            if not isinstance(record["docs"], str) or not record["docs"].strip():
                raise ValueError("User document directory is required")
            if type(record["allow_remote"]) is not bool:
                raise ValueError("User allow_remote must be a boolean")
            directory = (root / record["docs"]).resolve()
            if not directory.is_relative_to(root.resolve()) or not directory.is_dir():
                raise ValueError("User documents must stay within the authorized root")
            if directory not in self.scopes:
                self.scopes[directory] = tool_factory(directory)
            record["workspace"] = Workspace(directory, self.scopes[directory], record["allow_remote"])
        self.audit_file = Path(audit_file)
        if self.audit_file.resolve().is_relative_to(root.resolve()):
            raise ValueError("Store audit records outside the document directory")
        self.audit_file.parent.mkdir(parents=True, exist_ok=True)
        # Fail startup clearly if mandatory audit storage cannot be written.
        with self.audit_file.open("a", encoding="utf-8"):
            pass
        self.lock = threading.Lock()
        self.auth_slots = threading.BoundedSemaphore(2)
        self.dummy_hash = password_hash("unknown-user-placeholder")

    def authenticate(self, header):
        if not header or len(header) > 4096 or not header.startswith("Basic "):
            return None
        try:
            raw = base64.b64decode(header[6:], validate=True).decode("utf-8")
        except (ValueError, UnicodeError, binascii.Error):
            return None
        name, separator, password = raw.partition(":")
        if not separator or len(password) > 1024:
            return None
        record = self.users.get(name)
        with self.auth_slots:
            valid = verify_password(password, record["password_hash"] if record else self.dummy_hash)
        return (name, record["workspace"]) if valid and record else None

    def audit(self, user, action, status, elapsed):
        # Do not log URLs, filenames, questions, excerpts, credentials, or model errors.
        event = {"time": datetime.now(timezone.utc).isoformat(), "user": user,
                 "action": action, "status": status, "elapsed_ms": round(elapsed * 1000)}
        with self.lock, self.audit_file.open("a", encoding="utf-8") as output:
            output.write(json.dumps(event) + "\n")


def main():
    from getpass import getpass

    print(password_hash(getpass("New workspace password (12+ characters): ")))


if __name__ == "__main__":
    main()
