import os

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from download import DownloadError, download
from storage import NotFound, Storage

app = Flask(__name__)
app.json.ensure_ascii = False
app.config["MAX_CONTENT_LENGTH"] = 65536
store = Storage(web=True)


def field(name):
    data = request.get_json(silent=True)
    value = data.get(name) if isinstance(data, dict) else None
    if not isinstance(value, str) or not value.strip():
        raise DownloadError(400, f"Требуется строковое поле {name}")
    return value


@app.errorhandler(Exception)
def failure(exc):
    if isinstance(exc, NotFound):
        status, message = 404, str(exc)
    elif isinstance(exc, DownloadError):
        status, message = exc.status, str(exc)
    elif isinstance(exc, HTTPException):
        status, message = exc.code, exc.name
    else:
        status, message = 500, "Ошибка сервиса или хранилища"
        app.logger.error("Ошибка обработки запроса %s", type(exc).__name__)
    codes = {400: "VALIDATION_ERROR", 404: "NOT_FOUND", 415: "UNSUPPORTED_MEDIA_TYPE",
             502: "DOWNLOAD_ERROR", 500: "INTERNAL_ERROR"}
    return jsonify(error={"code": codes.get(status, "HTTP_ERROR"), "message": message}), status


@app.post("/albums")
def create_album():
    return jsonify(store.add_album(field("name"))), 201


@app.get("/albums")
def albums():
    return jsonify(albums=store.albums())


@app.post("/albums/<aid>/photos")
def create_photo(aid):
    store.album(aid)
    name = field("photo")
    return jsonify(store.add_photo(aid, name, download(field("url")))), 201


@app.get("/albums/<aid>/photos")
def photos(aid):
    return jsonify(store.list_photos(aid))


@app.delete("/albums/<aid>/photos/<pid>")
def delete_photo(aid, pid):
    store.delete_photo(aid, pid)
    return "", 204


@app.delete("/albums/<aid>")
def delete_album(aid):
    store.delete_album(aid)
    return "", 204


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
