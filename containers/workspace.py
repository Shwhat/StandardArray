import hmac
import os
from pathlib import Path
import secrets
from tempfile import NamedTemporaryFile

from flask import Flask, abort, redirect, render_template_string, request, send_from_directory, session, url_for
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config.update(SECRET_KEY=secrets.token_bytes(32), MAX_CONTENT_LENGTH=256 * 1024 * 1024,
                  SESSION_COOKIE_SECURE=True, SESSION_COOKIE_SAMESITE="Strict",
                  SESSION_COOKIE_NAME="standardarray_cad")
workspace = Path(os.environ["WORKSPACE"])
extensions = {".fcstd", ".step", ".stp", ".stl"}

PAGE = """
<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FreeCAD Workspace</title>
<style>
body{max-width:48rem;margin:3rem auto;padding:0 1.5rem;font:1rem/1.6 system-ui;color:#172534}
input,button{font:inherit}li{margin-block:.4rem}
</style>
<h1>FreeCAD Workspace</h1>
<p><a href="/vnc.html?autoconnect=1&amp;resize=scale">Open FreeCAD</a></p>
<p>Upload a model to open from <code>/work</code> in FreeCAD. Save edits in that folder, then download the file to attach to a DesignHub draft.</p>
<form action="{{ url_for('upload') }}" method="post" enctype="multipart/form-data">
<input type="hidden" name="csrf" value="{{ csrf }}">
<label for="file">Model file</label>
<input id="file" name="file" type="file" required accept=".FCStd,.step,.stp,.stl">
<button>Upload</button>
</form>
<h2>Workspace files</h2>
<ul>{% for name in files %}<li><a href="{{ url_for('download', name=name) }}">{{ name }}</a></li>
{% else %}<li>No files saved.</li>{% endfor %}</ul>
"""


def supported(path):
    return path.suffix.lower() in extensions


@app.get("/")
def home():
    files = sorted(path.name for path in workspace.iterdir()
                   if supported(path) and path.is_file() and not path.is_symlink())
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe()
    return render_template_string(PAGE, files=files, csrf=session["csrf"])


@app.post("/upload")
def upload():
    csrf = session.get("csrf")
    if not csrf or not hmac.compare_digest(csrf.encode(), request.form.get("csrf", "").encode()):
        abort(403)
    file = request.files.get("file")
    if not file or not file.filename:
        abort(400, "Select a model file.")
    name = secure_filename(file.filename)
    destination = workspace / name
    if not supported(destination):
        abort(400, "Upload FCStd, STEP or STL files.")
    with NamedTemporaryFile(dir=workspace, delete=False) as temporary:
        staged = Path(temporary.name)
        try:
            file.save(temporary)
            temporary.flush()
            os.link(staged, destination)
        except FileExistsError:
            abort(409, "A file with this name already exists. Rename your upload and try again.")
        finally:
            staged.unlink()
    return redirect(url_for("home"), code=303)


@app.get("/files/<name>")
def download(name):
    path = workspace / name
    if not supported(path) or path.is_symlink():
        abort(404)
    return send_from_directory(workspace, name, as_attachment=True)
