"""Smoke test an isolated StandardArray installation seeded with DesignHub test data."""

from argparse import ArgumentParser
from base64 import b64encode
from getpass import getpass
from hashlib import sha256
from http.cookiejar import CookieJar
import json
import os
import re
import ssl
from urllib.error import HTTPError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPCookieProcessor, HTTPSHandler, Request, build_opener
from uuid import uuid4


class Client:
    def __init__(self, url, basic=None):
        self.url = url.rstrip("/")
        # The local test stack uses a self-signed certificate.
        if urlsplit(url).hostname not in ("localhost", "127.0.0.1", "::1"):
            raise ValueError("Use this test with a loopback-bound, disposable stack.")
        tls = ssl._create_unverified_context()
        self.opener = build_opener(HTTPSHandler(context=tls), HTTPCookieProcessor(CookieJar()))
        self.headers = {"Origin": self.url}
        if basic:
            self.headers["Authorization"] = "Basic " + b64encode(basic.encode()).decode()

    def request(self, path, method="GET", data=None, content_type=None, expected=200):
        headers = self.headers.copy()
        if isinstance(data, dict):
            data = json.dumps(data).encode()
            content_type = "application/json"
        if content_type:
            headers["Content-Type"] = content_type
        try:
            response = self.opener.open(Request(self.url + path, data, headers, method=method), timeout=150)
        except HTTPError as error:
            if error.code == expected:
                return error.read()
            raise RuntimeError(f"{method} {path}: {error.code} {error.read()[:500]!r}") from error
        with response:
            assert response.status == expected, (method, path, response.status)
            return response.read()

    def json(self, path, method="GET", data=None):
        return json.loads(self.request(path, method, data))

    def sign_in(self, username, password):
        user = self.json("/api/signin", "POST", {"username": username, "password": password})
        self.headers["X-CSRF-Token"] = user["csrf"]
        return user


def token(html, name):
    match = re.search(rb'name="' + name.encode() + rb'"[^>]*value="([^"]+)"', html)
    assert match, f"Missing form token {name}"
    return match[1].decode()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-draft", action="store_true",
                        help="Generate a sample and leave it as an editable draft for browser testing.")
    args = parser.parse_args()
    secret = os.environ.get("CAD_SMOKE_PASSWORD") or getpass("CAD pilot password: ")
    seed_password = os.environ.get("DESIGNHUB_SMOKE_PASSWORD") or getpass("DesignHub seed password: ")
    credentials = f'{os.environ.get("CAD_USER", "engineer")}:{secret}'
    plm_address = os.environ.get("PLM_SMOKE_URL", "https://localhost:8444")
    cad_address = os.environ.get("CAD_SMOKE_URL", "https://localhost:8443")
    hub_address = os.environ.get("DESIGNHUB_SMOKE_URL", "https://localhost")

    Client(plm_address).request("/all-products", expected=401)
    Client(cad_address).request("/vnc.html", expected=401)
    plm = Client(plm_address, credentials)
    page = plm.request("/all-products")
    wizard = re.search(rb'action="(/run-freecad-wizard/([a-f0-9-]+))"', page)
    assert wizard, "The PLM FreeCAD wizard is unavailable"
    plm.request(wizard[1].decode(), "POST", urlencode({"csrf_token": token(page, "csrf_token")}).encode(),
                "application/x-www-form-urlencoded")
    stem = wizard[2].decode()
    files = {f"pilot-{stem}.{extension}": plm.request(f"/static/projects/{stem}.{extension}")
             for extension in ("FCStd", "step", "stl")}
    assert all(files.values()), "PLM generated an empty file"
    print("PLM generated and downloaded FCStd, STEP and STL.")

    if args.prepare_draft:
        hub = Client(hub_address)
        hub.sign_in("editor1", seed_password)
        label = f"StandardArray browser CAD pilot {uuid4().hex[:8]}"
        record, _ = create_draft(hub, files, label)
        print(f"Draft {record} is ready. Sign in as editor1 and enter {record} in the FreeCAD workspace.")
        return

    cad = Client(cad_address, credentials)
    cad.request("/vnc.html")
    name = f"smoke-{uuid4().hex}.FCStd"
    native = files[f"pilot-{stem}.FCStd"]
    boundary = uuid4().hex
    csrf = token(cad.request("/"), "csrf")
    upload = (f'--{boundary}\r\nContent-Disposition: form-data; name="csrf"\r\n\r\n{csrf}\r\n'
              f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
              "Content-Type: application/octet-stream\r\n\r\n").encode()
    upload += native + f"\r\n--{boundary}--\r\n".encode()
    cad.request("/upload", "POST", upload, f"multipart/form-data; boundary={boundary}")
    assert cad.request(f"/files/{name}") == native
    print(f"FreeCAD workspace returned the exact uploaded bytes for {name}.")

    archive_in_designhub(hub_address, seed_password, files, f"CAD pilot {name[6:14]}")


def create_draft(hub, files, label):
    created = hub.json("/api/items", "POST",
                       {"item": {"type": "part", "kind": "production", "title": label,
                                 "space": "SP-0001"}})
    record = created["id"]
    path = "/api/items/" + record
    draft = hub.json(path)
    attachments = []
    for name, data in files.items():
        result = hub.request("/api/files?name=" + quote(name), "POST", data, "application/octet-stream")
        upload = json.loads(result)
        assert upload["sha256"] == sha256(data).hexdigest()
        upload["role"] = "Native design files" if name.lower().endswith((".fcstd", ".sc")) else "3D model"
        attachments.append(upload)
    draft["item"]["files"] = attachments
    hub.json(path, "PUT", {"item": draft["item"], "base": draft["hash"], "comment": "Attach CAD files"})

    return record, attachments


def archive_in_designhub(hub_address, seed_password, files, label):
    hub = Client(hub_address)
    hub.sign_in("editor1", seed_password)
    record, attachments = create_draft(hub, files, label)
    path = "/api/items/" + record
    approver = Client(hub_address)
    approver_id = approver.sign_in("appr1", seed_password)["id"]
    change = hub.json("/api/change-orders", "POST",
                      {"title": label, "changeType": "Initial release", "homeSpace": "SP-0001",
                       "reason": "Verify CAD handoff", "description": "Release the pilot CAD files",
                       "items": [{"item": record, "action": "Release"}], "approvers": [approver_id]})
    order = "/api/change-orders/" + change["id"]
    hub.json(order + "/submit", "POST", {})
    approver.json(order + "/decision", "POST",
                  {"decision": "Approved", "password": seed_password, "comment": "Pilot verified"})
    authority = Client(hub_address)
    authority.sign_in("ra1", seed_password)
    authority.json(order + "/release", "POST", {"password": seed_password})
    released = authority.json(path)
    assert released["status"] == "Released", released["status"]
    for attached in attachments:
        name = attached["name"]
        body = authority.request(f'/api/records/{record}/files/{attached["sha256"]}?name={quote(name)}')
        assert body == files[name]
    print(f"DesignHub released {record} and returned all {len(files)} CAD files byte for byte.")



if __name__ == "__main__":
    main()
