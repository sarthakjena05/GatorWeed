"""GatorWeed Flask web controller (M2 module M5). Endpoints follow docs/api_contract.md v0.2."""
from __future__ import annotations

import datetime
import os
import secrets
from pathlib import Path

from flask import Flask, jsonify, render_template, request, session
from werkzeug.exceptions import HTTPException, RequestEntityTooLarge

from gatorweed.inference import InferenceEngine
from gatorweed.knowledge_base import KnowledgeBase, TraitError
from gatorweed.photo_checker import Photo, PhotoChecker
from gatorweed.session import ROLES, WHOLE_PATCH, SessionStore

ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp"}


def error(status: int, code: str, message: str, details: dict | None = None):
    return jsonify({"error": {"code": code, "message": message, "details": details or {}}}), status


def create_app(photo_checker=None, data_dir=None, today=datetime.date.today, secret_key=None) -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024
    # Signs the session cookie. Random per process unless GATORWEED_SECRET_KEY is set; sessions are in memory
    # anyway, so a restart loses nothing extra.
    app.secret_key = secret_key or os.environ.get("GATORWEED_SECRET_KEY") or secrets.token_hex(32)
    app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")

    kb = KnowledgeBase(data_dir or Path(__file__).parent / "data").load()
    engine = InferenceEngine(kb)
    store = SessionStore(kb, engine, today)
    checker = photo_checker if photo_checker is not None else PhotoChecker()
    app.extensions["gatorweed"] = {"kb": kb, "engine": engine, "store": store, "checker": checker}

    def current():
        sid, sess = store.get(session.get("sid"))
        session["sid"] = sid
        return sess

    # ---------------------------------------------------------------- pages
    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/traits")
    def traits():
        return jsonify({"traits": [kb.trait_schema(t) for t in kb.traits]})

    @app.get("/api/weeds")
    def weeds():
        return jsonify({"weeds": [p.to_dict() for p in kb.profiles.values()]})

    @app.get("/api/weeds/<weed_id>")
    def weed(weed_id):
        prof = kb.get_profile(weed_id)
        if prof is None:
            return error(404, "not_found", f"No weed with id {weed_id!r}")
        return jsonify(prof.to_dict())

    # ---------------------------------------------------------------- photos
    @app.post("/api/photos/validate")
    def validate_photos():
        extra_files = set(request.files) - set(ROLES)
        extra_fields = set(request.form) - {WHOLE_PATCH}
        if extra_files or extra_fields:
            return error(400, "invalid_photo_field", "Unexpected upload field(s).",
                         {"fields": sorted(extra_files | extra_fields)})
        whole_patch = request.form.get(WHOLE_PATCH)
        if whole_patch is not None and whole_patch not in ("yes", "no"):
            return error(400, "invalid_photo_field", f"{WHOLE_PATCH} must be 'yes' or 'no'.")

        results, facts = {}, {}
        for role in ROLES:
            f = request.files.get(role)
            if f is None or not f.filename:
                results[role] = None
                continue
            ext = Path(f.filename).suffix.lower()
            if ext not in ALLOWED_EXT or (f.mimetype and f.mimetype not in ALLOWED_MIME | {"application/octet-stream"}):
                return error(415, "unsupported_media_type", "Photos must be JPEG, PNG or WebP.",
                             {"role": role, "filename": f.filename})
            photo = Photo(role=role, filename=f.filename, data=f.read())
            try:
                res = checker.check(photo)
                facts[role] = checker.to_facts(res)
            except NotImplementedError:
                return error(503, "photo_checker_unavailable", "PhotoChecker is not implemented yet.")
            results[role] = res.to_dict()
        return jsonify(current().add_photos(results, facts, whole_patch))

    # ---------------------------------------------------------------- identification
    @app.post("/api/identify")
    def identify():
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or not isinstance(body.get("traits"), dict):
            return error(400, "invalid_json", 'Body must be JSON like {"traits": {...}}.')
        return jsonify(current().add_traits(body["traits"]))

    @app.post("/api/followup")
    def followup():
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or "trait" not in body or "value" not in body:
            return error(400, "invalid_json", 'Body must be JSON like {"trait": ..., "value": ...}.')
        return jsonify(current().answer_followup(body["trait"], body["value"]))

    @app.post("/api/reset")
    def reset():
        store.reset(session.pop("sid", None))
        return jsonify({"status": "reset"})

    # ---------------------------------------------------------------- errors
    @app.errorhandler(TraitError)
    def trait_error(e: TraitError):
        status = 409 if e.code in ("no_active_identification", "unexpected_followup_trait") else 400
        return error(status, e.code, e.message, e.details)

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(e):
        return error(413, "file_too_large", "Upload is larger than 10 MB.")

    @app.errorhandler(HTTPException)
    def http_error(e: HTTPException):
        code = {404: "not_found", 405: "method_not_allowed"}.get(e.code, "http_error")
        return error(e.code, code, e.description or e.name)

    @app.errorhandler(Exception)
    def internal(e):
        app.logger.exception("Unhandled error")
        return error(500, "internal_error", "Unexpected server error.")

    return app


app = create_app()

if __name__ == "__main__":
    # Debugger off by default (it allows code execution). Enable locally with GATORWEED_DEBUG=1.
    app.run(host="127.0.0.1", port=5000, debug=os.environ.get("GATORWEED_DEBUG") == "1")
