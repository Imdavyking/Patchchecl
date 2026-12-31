"""Saves a cabinet report to Box through the Sprite's Box connector, which holds the OAuth token."""
import datetime, json, os, urllib.error, urllib.request, uuid

GATEWAY = os.getenv("BOX_GATEWAY", "").rstrip("/")
FOLDER = "PackCheck"

def post(path, body, kind):
    req = urllib.request.Request(GATEWAY + path, body, {"Content-Type": kind})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def existing_id(err):
    """Box answers 409 when the name is taken, and says which item has it."""
    if err.code != 409:
        raise err
    found = json.load(err)["context_info"]["conflicts"]
    return (found[0] if isinstance(found, list) else found)["id"]

def folder_id():
    body = json.dumps({"name": FOLDER, "parent": {"id": "0"}}).encode()
    try:
        return post("/2.0/folders", body, "application/json")["id"]
    except urllib.error.HTTPError as err:
        return existing_id(err)

def multipart(attributes, name, content):
    """Box needs the attributes part before the file part."""
    mark = uuid.uuid4().hex
    body = (f'--{mark}\r\nContent-Disposition: form-data; name="attributes"\r\n\r\n{json.dumps(attributes)}\r\n'
            f'--{mark}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
            f'Content-Type: text/plain; charset=utf-8\r\n\r\n').encode() + content + f"\r\n--{mark}--\r\n".encode()
    return body, "multipart/form-data; boundary=" + mark

def save(name, text):
    """Upload a text file, or add a new version if it is already there."""
    if not GATEWAY:
        raise ValueError("Box is not set up on this server.")
    attributes = {"name": name, "parent": {"id": folder_id()}}
    try:
        post("/upload/files/content", *multipart(attributes, name, text.encode()))
    except urllib.error.HTTPError as err:
        post(f"/upload/files/{existing_id(err)}/content", *multipart({"name": name}, name, text.encode()))
    return f"{FOLDER}/{name}"

def report(items, today=None):
    lines = [f"PackCheck cabinet report, {today or datetime.date.today()}",
             "Sample data. A register match is NOT proof that a pack is genuine.",
             f"{sum(i['attention'] for i in items)} of {len(items)} need attention."]
    for i in items:
        lines += ["", f"{i['name']} ({i['person']})", i["expiry_note"],
                  f"Register: {i['verdict']}. {' '.join(i['reasons'])}"]
    return "\n".join(lines) + "\n"
