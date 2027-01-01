"""Offline-first content sync for NECTA BOX PRO V4.

Admin publishes materials + published announcements to a GitHub content repo.
Every installed app checks the manifest when internet is available, downloads
new/changed files into its local cache, stores them in SQLite and creates
notifications; after that everything works offline from the local cache.
"""

import base64
import hashlib
import http.client
import json
import os
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path

import database

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "cloud_config.json")

DEFAULT_CONFIG = {
    "owner": "codex-cassano",
    "repo": "NECTA-BOX-CONTENT",
    "branch": "main",
    "release_tag": "content-latest",
    "manifest_path": "manifest.json",
    "api_base": "https://api.github.com",
}

USER_AGENT = "NECTA-BOX-PRO/4.0"
TOKEN_SETTING = "cloud_github_token"
CONFIG_OVERRIDE_SETTING = "cloud_config_override"
LAST_SYNC_SETTING = "cloud_last_sync"
LAST_ERROR_SETTING = "cloud_last_error"

MATERIALS_DIR = database.DATA_FOLDER / "cloud_materials"


# ---------------------------------------------------------------- config

def _read_public_config_file():
    data = {}
    try:
        if os.path.isfile(CONFIG_FILE):
            with open(CONFIG_FILE, "r", encoding="utf-8") as handle:
                loaded = json.load(handle)
                if isinstance(loaded, dict):
                    data = loaded
    except Exception:
        data = {}
    return data


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    cfg.update(_read_public_config_file())
    try:
        override = database.get_setting(CONFIG_OVERRIDE_SETTING)
        if override:
            loaded = json.loads(override)
            if isinstance(loaded, dict):
                cfg.update(loaded)
    except Exception:
        pass
    return cfg


def get_token():
    try:
        return (database.get_setting(TOKEN_SETTING, "") or "").strip()
    except Exception:
        return ""


def save_config(owner, repo, branch="main", token=None):
    cfg = dict(DEFAULT_CONFIG)
    cfg["owner"] = str(owner or "").strip()
    cfg["repo"] = str(repo or "").strip()
    branch = str(branch or "main").strip() or "main"
    cfg["branch"] = branch

    public_data = {
        "owner": cfg["owner"],
        "repo": cfg["repo"],
        "branch": cfg["branch"],
        "release_tag": cfg["release_tag"],
        "manifest_path": cfg["manifest_path"],
        "api_base": cfg["api_base"],
    }

    written = False
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as handle:
            json.dump(public_data, handle, indent=2)
        written = True
    except Exception:
        written = False

    try:
        database.save_setting(
            CONFIG_OVERRIDE_SETTING,
            json.dumps(public_data)
        )
    except Exception:
        pass

    if token is not None and str(token).strip():
        database.save_setting(TOKEN_SETTING, str(token).strip())

    return written, public_data


# ---------------------------------------------------------------- helpers

def _api_url(cfg, path):
    base = str(cfg.get("api_base") or DEFAULT_CONFIG["api_base"]).rstrip("/")
    return base + path


def _raw_manifest_url(cfg):
    if cfg.get("manifest_url"):
        return str(cfg["manifest_url"])
    owner = urllib.parse.quote(str(cfg["owner"]))
    repo = urllib.parse.quote(str(cfg["repo"]))
    branch = urllib.parse.quote(str(cfg["branch"]))
    path = urllib.parse.quote(str(cfg.get("manifest_path") or "manifest.json"))
    return (
        f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{path}"
        f"?t={int(time.time())}"
    )


def safe_filename(name):
    base = os.path.basename(str(name or "file")).strip() or "file"
    cleaned = []
    for char in base:
        if char.isalnum() or char in "._- ":
            cleaned.append(char)
        else:
            cleaned.append("_")
    result = "".join(cleaned).strip(" .")
    if not result:
        result = "file"
    return result[:120]


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _http_json(method, url, token=None, payload=None, timeout=25):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": USER_AGENT,
    }
    body = None
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"

    request = urllib.request.Request(
        url, data=body, headers=headers, method=method
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
            data = json.loads(raw.decode("utf-8")) if raw else None
            return response.status, data
    except urllib.error.HTTPError as error:
        raw = error.read()
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception:
            data = {"message": raw.decode("utf-8", "replace")[:300]}
        return error.code, data


def _error_message(payload):
    if isinstance(payload, dict):
        return str(payload.get("message") or payload)
    return str(payload)


# ---------------------------------------------------------------- publish

def _ensure_release(cfg, token):
    owner = urllib.parse.quote(str(cfg["owner"]))
    repo = urllib.parse.quote(str(cfg["repo"]))
    tag = urllib.parse.quote(str(cfg["release_tag"]))

    status, data = _http_json(
        "GET",
        _api_url(cfg, f"/repos/{owner}/{repo}/releases/tags/{tag}"),
        token
    )
    if status == 200 and isinstance(data, dict):
        return data

    status, data = _http_json(
        "POST",
        _api_url(cfg, f"/repos/{owner}/{repo}/releases"),
        token,
        {
            "tag_name": cfg["release_tag"],
            "target_commitish": cfg["branch"],
            "name": "NECTA BOX PRO - Shared Content",
            "body": (
                "Shared learning materials for the NECTA BOX PRO app. "
                "Managed automatically by the admin Cloud Sync panel."
            ),
            "draft": False,
            "prerelease": True,
        }
    )
    if status in (200, 201) and isinstance(data, dict):
        return data
    raise RuntimeError(
        f"GitHub release error ({status}): {_error_message(data)}. "
        "Make sure the repository exists, contains at least one commit "
        "(create it with a README) and the token has Contents write access."
    )


def _upload_asset(cfg, token, release_id, asset_name, file_path):
    owner = urllib.parse.quote(str(cfg["owner"]))
    repo = urllib.parse.quote(str(cfg["repo"]))
    name = urllib.parse.quote(asset_name)
    request_path = (
        f"/repos/{owner}/{repo}/releases/{release_id}/assets?name={name}"
    )
    size = os.path.getsize(file_path)

    connection = http.client.HTTPSConnection("uploads.github.com", timeout=120)
    try:
        connection.putrequest("POST", request_path)
        connection.putheader("Authorization", f"Bearer {token}")
        connection.putheader("Accept", "application/vnd.github+json")
        connection.putheader("User-Agent", USER_AGENT)
        connection.putheader("Content-Type", "application/octet-stream")
        connection.putheader("Content-Length", str(size))
        connection.endheaders()

        with open(file_path, "rb") as handle:
            while True:
                chunk = handle.read(1024 * 1024)
                if not chunk:
                    break
                connection.send(chunk)

        response = connection.getresponse()
        raw = response.read()
        status = response.status
    finally:
        connection.close()

    if status not in (200, 201):
        try:
            payload = json.loads(raw.decode("utf-8"))
        except Exception:
            payload = raw.decode("utf-8", "replace")[:300]
        raise RuntimeError(
            f"GitHub asset upload failed ({status}): {_error_message(payload)}"
        )
    return json.loads(raw.decode("utf-8"))


def _delete_asset(cfg, token, asset_id):
    owner = urllib.parse.quote(str(cfg["owner"]))
    repo = urllib.parse.quote(str(cfg["repo"]))
    _http_json(
        "DELETE",
        _api_url(cfg, f"/repos/{owner}/{repo}/releases/assets/{asset_id}"),
        token
    )


def _put_manifest(cfg, token, manifest):
    owner = urllib.parse.quote(str(cfg["owner"]))
    repo = urllib.parse.quote(str(cfg["repo"]))
    path = str(cfg.get("manifest_path") or "manifest.json").strip("/")
    url = _api_url(cfg, f"/repos/{owner}/{repo}/contents/{path}")

    sha = None
    for _ in range(2):
        status, data = _http_json("GET", url, token)
        if status == 200 and isinstance(data, dict):
            sha = data.get("sha")
        payload = {
            "message": "Update NECTA BOX PRO content manifest",
            "content": base64.b64encode(
                json.dumps(manifest, indent=2, ensure_ascii=False).encode("utf-8")
            ).decode("ascii"),
            "branch": cfg["branch"],
        }
        if sha:
            payload["sha"] = sha

        status, data = _http_json("PUT", url, token, payload)
        if status in (200, 201):
            return data
        if status != 409:
            raise RuntimeError(
                f"GitHub manifest update failed ({status}): {_error_message(data)}"
            )
    raise RuntimeError("GitHub manifest update failed after retry.")


def publish_to_cloud(progress=None):
    cfg = load_config()
    token = get_token()
    owner = str(cfg.get("owner") or "").strip()
    repo = str(cfg.get("repo") or "").strip()

    if not owner or not repo:
        raise RuntimeError("Set the GitHub owner and repository in Cloud Sync first.")
    if not token:
        raise RuntimeError(
            "GitHub token is not set. Paste your fine-grained token in "
            "Admin -> Cloud Sync and press Save Settings."
        )

    def report(message):
        if progress:
            try:
                progress(message)
            except Exception:
                pass

    database.initialize_database()
    report("Connecting to GitHub release...")
    release = _ensure_release(cfg, token)
    release_id = release.get("id")
    release_assets = {
        asset.get("name"): asset
        for asset in (release.get("assets") or [])
        if isinstance(asset, dict)
    }

    uploaded = 0
    skipped_files = []
    materials = []
    announcements = []

    with database.get_connection() as connection:
        content_rows = [
            dict(row)
            for row in connection.execute(
                "SELECT * FROM content ORDER BY id ASC"
            ).fetchall()
        ]
        announcement_rows = [
            dict(row)
            for row in connection.execute(
                "SELECT * FROM announcements WHERE status = 'Published' "
                "ORDER BY id ASC"
            ).fetchall()
        ]

        for row in content_rows:
            cloud_id = str(row.get("cloud_id") or "").strip()
            if not cloud_id:
                cloud_id = uuid.uuid4().hex
                connection.execute(
                    "UPDATE content SET cloud_id = ? WHERE id = ?",
                    (cloud_id, row["id"])
                )
                row["cloud_id"] = cloud_id

        for row in announcement_rows:
            cloud_id = str(row.get("cloud_id") or "").strip()
            if not cloud_id:
                cloud_id = uuid.uuid4().hex
                connection.execute(
                    "UPDATE announcements SET cloud_id = ? WHERE id = ?",
                    (cloud_id, row["id"])
                )
                row["cloud_id"] = cloud_id

        connection.commit()

    for row in content_rows:
        file_path = str(row.get("file_path") or "")
        if not os.path.isfile(file_path):
            skipped_files.append(
                f"{row.get('title') or os.path.basename(file_path)} (file missing)"
            )
            continue

        cloud_id = str(row["cloud_id"])
        original_name = safe_filename(os.path.basename(file_path))
        report(f"Checking {original_name}...")
        digest = sha256_file(file_path)
        size = os.path.getsize(file_path)
        asset_name = f"{cloud_id}_{digest[:12]}_{original_name}"

        # Remove stale assets of this material when it was replaced.
        for existing_name, asset in list(release_assets.items()):
            if not existing_name.startswith(cloud_id + "_"):
                continue
            if existing_name == asset_name:
                continue
            _delete_asset(cfg, token, asset.get("id"))
            release_assets.pop(existing_name, None)

        asset = release_assets.get(asset_name)
        if asset is None:
            report(f"Uploading {original_name} ({size // 1024} KB)...")
            asset = _upload_asset(
                cfg, token, release_id, asset_name, file_path
            )
            release_assets[asset_name] = asset
            uploaded += 1

        materials.append({
            "cloud_id": cloud_id,
            "title": row.get("title") or original_name,
            "category": row.get("category") or "",
            "content_type": row.get("content_type") or "note",
            "description": row.get("description") or "",
            "file_name": original_name,
            "asset_name": asset_name,
            "size": size,
            "sha256": digest,
            "url": asset.get("browser_download_url")
            or f"https://github.com/{owner}/{repo}/releases/download/"
               f"{cfg['release_tag']}/{urllib.parse.quote(asset_name)}",
            "date_added": row.get("date_added") or "",
        })

    for row in announcement_rows:
        announcements.append({
            "cloud_id": str(row["cloud_id"]),
            "title": row.get("title") or "",
            "message": row.get("message") or "",
            "author": row.get("author") or "Admin",
            "date_created": row.get("date_created") or "",
            "date_updated": row.get("date_updated") or "",
        })

    manifest = {
        "schema": 1,
        "updated_at": datetime.now().isoformat(timespec="seconds"),
        "materials": materials,
        "announcements": announcements,
    }

    report("Updating manifest.json...")
    _put_manifest(cfg, token, manifest)

    try:
        database.save_setting(
            "cloud_last_publish",
            datetime.now().isoformat(timespec="seconds")
        )
        database.save_setting(LAST_ERROR_SETTING, "")
    except Exception:
        pass

    return {
        "materials": len(materials),
        "announcements": len(announcements),
        "uploaded": uploaded,
        "skipped": skipped_files,
    }


# ---------------------------------------------------------------- fetch/sync

def fetch_manifest(cfg=None, timeout=15):
    cfg = cfg or load_config()
    url = _raw_manifest_url(cfg)
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Cache-Control": "no-cache",
        }
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
            data = json.loads(raw.decode("utf-8"))
            return data if isinstance(data, dict) else None
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise


def _download_file(url, destination, expected_sha=None, expected_size=None):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp_path = str(destination) + ".part"
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT}
    )
    digest = hashlib.sha256()
    total = 0

    try:
        with urllib.request.urlopen(request, timeout=60) as response, open(
            temp_path, "wb"
        ) as output:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                output.write(chunk)
                digest.update(chunk)
                total += len(chunk)
        if expected_size and int(expected_size) > 0 and total != int(expected_size):
            raise RuntimeError(
                f"Download size mismatch ({total} != {expected_size})"
            )
        if expected_sha and digest.hexdigest().lower() != str(expected_sha).lower():
            raise RuntimeError("Download checksum mismatch")
        os.replace(temp_path, str(destination))
    except Exception:
        try:
            if os.path.exists(temp_path):
                os.remove(temp_path)
        except Exception:
            pass
        raise
    return destination


def _material_needs_download(existing, manifest_item, cache_path):
    if existing is not None:
        current_path = str(existing.get("file_path") or "")
        if current_path and os.path.isfile(current_path):
            expected_size = manifest_item.get("size")
            if not expected_size or os.path.getsize(current_path) == int(expected_size):
                return False, Path(current_path)

    if os.path.isfile(cache_path):
        expected_size = manifest_item.get("size")
        if not expected_size or os.path.getsize(cache_path) == int(expected_size):
            return False, Path(cache_path)

    return True, Path(cache_path)


def sync_from_cloud(progress=None):
    cfg = load_config()
    manifest = fetch_manifest(cfg)
    if not manifest:
        return {
            "connected": True,
            "added_materials": 0,
            "updated_materials": 0,
            "added_announcements": 0,
            "updated_announcements": 0,
            "deleted_materials": 0,
            "deleted_announcements": 0,
            "errors": [],
            "note": "No manifest published yet.",
        }

    def report(message):
        if progress:
            try:
                progress(message)
            except Exception:
                pass

    database.initialize_database()
    MATERIALS_DIR.mkdir(parents=True, exist_ok=True)

    added_materials = 0
    updated_materials = 0
    added_announcements = 0
    updated_announcements = 0
    deleted_materials = 0
    deleted_announcements = 0
    errors = []

    manifest_materials = manifest.get("materials") or []
    manifest_announcements = manifest.get("announcements") or []

    material_cloud_ids = {
        str(item.get("cloud_id"))
        for item in manifest_materials
        if isinstance(item, dict) and item.get("cloud_id")
    }
    announcement_cloud_ids = {
        str(item.get("cloud_id"))
        for item in manifest_announcements
        if isinstance(item, dict) and item.get("cloud_id")
    }

    with database.get_connection() as connection:
        for item in manifest_materials:
            if not isinstance(item, dict):
                continue
            cloud_id = str(item.get("cloud_id") or "").strip()
            if not cloud_id:
                continue

            try:
                title = str(item.get("title") or "Untitled material").strip()
                category = str(item.get("category") or "").strip()
                content_type = str(item.get("content_type") or "note").strip()
                if content_type not in ("exam", "note", "video"):
                    content_type = "note"
                description = str(item.get("description") or "")
                file_name = safe_filename(item.get("file_name") or f"{cloud_id}.bin")
                cache_path = MATERIALS_DIR / f"{cloud_id}_{file_name}"

                existing = connection.execute(
                    "SELECT * FROM content WHERE cloud_id = ?",
                    (cloud_id,)
                ).fetchone()

                if existing is None:
                    existing = connection.execute(
                        "SELECT * FROM content WHERE content_type = ? "
                        "AND file_path = ?",
                        (content_type, str(cache_path))
                    ).fetchone()

                needs_download, target_path = _material_needs_download(
                    dict(existing) if existing else None,
                    item,
                    cache_path
                )

                if needs_download:
                    url = str(item.get("url") or "")
                    if not url:
                        errors.append(f"{title}: missing download URL")
                        continue
                    report(f"Downloading {title}...")
                    _download_file(
                        url,
                        target_path,
                        expected_sha=item.get("sha256"),
                        expected_size=item.get("size"),
                    )

                local_path = str(target_path)
                if existing is None:
                    cursor = connection.execute("""
                        INSERT INTO content (
                            title, category, content_type, file_path,
                            description, date_added, cloud_id
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (
                        title,
                        category,
                        content_type,
                        local_path,
                        description,
                        str(item.get("date_added") or datetime.now().isoformat(timespec="seconds")),
                        cloud_id,
                    ))
                    content_id = cursor.lastrowid
                    database.create_student_notifications(
                        connection,
                        "material",
                        content_id,
                        "New Learning Material",
                        f"{title} has been added."
                    )
                    added_materials += 1
                else:
                    changed = False
                    if existing["title"] != title or existing["category"] != category \
                            or existing["description"] != description \
                            or existing["content_type"] != content_type \
                            or existing["file_path"] != local_path \
                            or (existing["cloud_id"] or "") != cloud_id:
                        changed = True
                        connection.execute("""
                            UPDATE content
                            SET title = ?, category = ?, content_type = ?,
                                file_path = ?, description = ?, cloud_id = ?
                            WHERE id = ?
                        """, (
                            title, category, content_type, local_path,
                            description, cloud_id, existing["id"]
                        ))
                    if changed:
                        updated_materials += 1
                connection.commit()
            except Exception as error:
                errors.append(f"{item.get('title') or cloud_id}: {error}")

        for item in manifest_announcements:
            if not isinstance(item, dict):
                continue
            cloud_id = str(item.get("cloud_id") or "").strip()
            if not cloud_id:
                continue
            try:
                title = str(item.get("title") or "Announcement").strip()
                message = str(item.get("message") or "")
                author = str(item.get("author") or "Admin")
                date_created = str(
                    item.get("date_created")
                    or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                )
                date_updated = str(item.get("date_updated") or date_created)

                existing = connection.execute(
                    "SELECT * FROM announcements WHERE cloud_id = ?",
                    (cloud_id,)
                ).fetchone()

                if existing is None:
                    cursor = connection.execute("""
                        INSERT INTO announcements (
                            title, message, author, status,
                            date_created, date_updated, cloud_id
                        )
                        VALUES (?, ?, ?, 'Published', ?, ?, ?)
                    """, (
                        title, message, author,
                        date_created, date_updated, cloud_id
                    ))
                    announcement_id = cursor.lastrowid
                    database.create_student_notifications(
                        connection,
                        "announcement",
                        announcement_id,
                        title,
                        message
                    )
                    added_announcements += 1
                elif existing["title"] != title or existing["message"] != message:
                    connection.execute("""
                        UPDATE announcements
                        SET title = ?, message = ?, status = 'Published',
                            date_updated = ?
                        WHERE id = ?
                    """, (title, message, date_updated, existing["id"]))
                    updated_announcements += 1
                connection.commit()
            except Exception as error:
                errors.append(f"Announcement {item.get('title')}: {error}")

        # Remove synced items that the admin deleted from the manifest.
        synced_content = connection.execute(
            "SELECT id, cloud_id, file_path FROM content "
            "WHERE cloud_id IS NOT NULL AND cloud_id != ''"
        ).fetchall()
        for row in synced_content:
            if str(row["cloud_id"]) in material_cloud_ids:
                continue
            database.delete_notifications_for_item(
                connection, "material", row["id"]
            )
            connection.execute("DELETE FROM content WHERE id = ?", (row["id"],))
            file_path = str(row["file_path"] or "")
            try:
                if file_path and Path(file_path).resolve().parent == MATERIALS_DIR.resolve() \
                        and os.path.isfile(file_path):
                    os.remove(file_path)
            except Exception:
                pass
            deleted_materials += 1

        synced_announcements = connection.execute(
            "SELECT id, cloud_id FROM announcements "
            "WHERE cloud_id IS NOT NULL AND cloud_id != ''"
        ).fetchall()
        for row in synced_announcements:
            if str(row["cloud_id"]) in announcement_cloud_ids:
                continue
            database.delete_notifications_for_item(
                connection, "announcement", row["id"]
            )
            connection.execute(
                "DELETE FROM announcements WHERE id = ?", (row["id"],)
            )
            deleted_announcements += 1

        connection.commit()

    try:
        database.save_setting(
            LAST_SYNC_SETTING,
            datetime.now().isoformat(timespec="seconds")
        )
        database.save_setting(LAST_ERROR_SETTING, "")
    except Exception:
        pass

    return {
        "connected": True,
        "added_materials": added_materials,
        "updated_materials": updated_materials,
        "added_announcements": added_announcements,
        "updated_announcements": updated_announcements,
        "deleted_materials": deleted_materials,
        "deleted_announcements": deleted_announcements,
        "errors": errors,
        "updated_at": manifest.get("updated_at") or "",
    }


def has_new_items(result):
    if not result:
        return False
    return (
        int(result.get("added_materials", 0)) > 0
        or int(result.get("added_announcements", 0)) > 0
    )


# ---------------------------------------------------------------- auto sync

_AUTO_STATE = {"running": False, "last_checked": 0.0}


def auto_sync_async(app, on_result=None, delay_ms=3000, interval_ms=600000):
    """Check the cloud in a background thread after startup and every 10 min."""
    def tick():
        cfg = load_config()
        if not str(cfg.get("owner") or "").strip() or not str(cfg.get("repo") or "").strip():
            try:
                app.after(interval_ms, tick)
            except Exception:
                pass
            return
        if not _AUTO_STATE["running"]:
            _AUTO_STATE["running"] = True

            def worker():
                result = None
                error = None
                try:
                    result = sync_from_cloud()
                except Exception as exc:
                    error = str(exc)
                    try:
                        database.save_setting(LAST_ERROR_SETTING, error)
                    except Exception:
                        pass
                _AUTO_STATE["running"] = False
                _AUTO_STATE["last_checked"] = time.time()
                if on_result:
                    def finish():
                        try:
                            on_result(result, error)
                        except Exception:
                            pass
                    try:
                        app.after(0, finish)
                    except Exception:
                        pass
                else:
                    try:
                        app.after(0, lambda: None)
                    except Exception:
                        pass

            threading.Thread(target=worker, daemon=True).start()

        try:
            app.after(interval_ms, tick)
        except Exception:
            pass

    try:
        app.after(delay_ms, tick)
    except Exception:
        pass
