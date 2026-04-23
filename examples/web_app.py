# Copyright (c) Meta Platforms, Inc. and affiliates.
# This source code is licensed under the MIT license found in the
# LICENSE file in the root directory of this source tree.

from datetime import datetime
from pathlib import Path
from threading import Lock, Thread
import base64
import json
import traceback
import uuid

import cv2
import numpy as np
import requests
import yaml
from flask import Flask, jsonify, render_template, request, send_from_directory
from PIL import Image, ImageOps
from werkzeug.exceptions import HTTPException
from werkzeug.utils import secure_filename

from annotations_to_animation import annotations_to_animation
from image_to_annotations import _ensure_bgr_image, _ensure_grayscale_image, segment


ROOT_DIR = Path(__file__).resolve().parent
UPLOAD_ROOT = ROOT_DIR / "web_outputs"
UPLOAD_ROOT.mkdir(exist_ok=True)

MOTIONS = {
    "dab": {
        "name": "Dab",
        "group": "Dance",
        "motion_cfg": ROOT_DIR / "config" / "motion" / "dab.yaml",
        "retarget_cfg": ROOT_DIR / "config" / "retarget" / "fair1_ppf.yaml",
    },
    "jumping": {
        "name": "Jumping",
        "group": "Jumping",
        "motion_cfg": ROOT_DIR / "config" / "motion" / "jumping.yaml",
        "retarget_cfg": ROOT_DIR / "config" / "retarget" / "fair1_ppf.yaml",
    },
    "wave_hello": {
        "name": "Wave Hello",
        "group": "Funny",
        "motion_cfg": ROOT_DIR / "config" / "motion" / "wave_hello.yaml",
        "retarget_cfg": ROOT_DIR / "config" / "retarget" / "fair1_ppf.yaml",
    },
    "zombie": {
        "name": "Zombie",
        "group": "Funny",
        "motion_cfg": ROOT_DIR / "config" / "motion" / "zombie.yaml",
        "retarget_cfg": ROOT_DIR / "config" / "retarget" / "fair1_ppf.yaml",
    },
    "jumping_jacks": {
        "name": "Jumping Jacks",
        "group": "Jumping",
        "motion_cfg": ROOT_DIR / "config" / "motion" / "jumping_jacks.yaml",
        "retarget_cfg": ROOT_DIR / "config" / "retarget" / "cmu1_pfp.yaml",
    },
    "jesse_dance": {
        "name": "Jesse Dance",
        "group": "Dance",
        "motion_cfg": ROOT_DIR / "config" / "motion" / "jesse_dance.yaml",
        "retarget_cfg": ROOT_DIR / "config" / "retarget" / "mixamo_fff.yaml",
    },
    "groove": {
        "name": "Groove",
        "group": "Dance",
        "motion_cfg": ROOT_DIR / "config" / "motion" / "groove.yaml",
        "retarget_cfg": ROOT_DIR / "config" / "retarget" / "mixamo_fff.yaml",
    },
    "dab_loop": {
        "name": "Dab Loop",
        "group": "Dance",
        "motion_cfg": ROOT_DIR / "config" / "motion" / "dab_loop.yaml",
        "retarget_cfg": ROOT_DIR / "config" / "retarget" / "fair1_ppf.yaml",
    },
    "sway": {
        "name": "Sway",
        "group": "Dance",
        "motion_cfg": ROOT_DIR / "config" / "motion" / "sway.yaml",
        "retarget_cfg": ROOT_DIR / "config" / "retarget" / "mixamo_fff.yaml",
    },
    "pose_pop": {
        "name": "Pose Pop",
        "group": "Dance",
        "motion_cfg": ROOT_DIR / "config" / "motion" / "pose_pop.yaml",
        "retarget_cfg": ROOT_DIR / "config" / "retarget" / "mixamo_fff.yaml",
    },
    "hello_short": {
        "name": "Hello Short",
        "group": "Funny",
        "motion_cfg": ROOT_DIR / "config" / "motion" / "hello_short.yaml",
        "retarget_cfg": ROOT_DIR / "config" / "retarget" / "fair1_ppf.yaml",
    },
    "hello_big": {
        "name": "Hello Big",
        "group": "Funny",
        "motion_cfg": ROOT_DIR / "config" / "motion" / "hello_big.yaml",
        "retarget_cfg": ROOT_DIR / "config" / "retarget" / "fair1_ppf.yaml",
    },
    "zombie_shuffle": {
        "name": "Zombie Shuffle",
        "group": "Funny",
        "motion_cfg": ROOT_DIR / "config" / "motion" / "zombie_shuffle.yaml",
        "retarget_cfg": ROOT_DIR / "config" / "retarget" / "fair1_ppf.yaml",
    },
    "zombie_stomp": {
        "name": "Zombie Stomp",
        "group": "Funny",
        "motion_cfg": ROOT_DIR / "config" / "motion" / "zombie_stomp.yaml",
        "retarget_cfg": ROOT_DIR / "config" / "retarget" / "fair1_ppf.yaml",
    },
    "hop": {
        "name": "Hop",
        "group": "Jumping",
        "motion_cfg": ROOT_DIR / "config" / "motion" / "hop.yaml",
        "retarget_cfg": ROOT_DIR / "config" / "retarget" / "fair1_ppf.yaml",
    },
    "jump_pose": {
        "name": "Jump Pose",
        "group": "Jumping",
        "motion_cfg": ROOT_DIR / "config" / "motion" / "jump_pose.yaml",
        "retarget_cfg": ROOT_DIR / "config" / "retarget" / "fair1_ppf.yaml",
    },
    "cardio_burst": {
        "name": "Cardio Burst",
        "group": "Jumping",
        "motion_cfg": ROOT_DIR / "config" / "motion" / "cardio_burst.yaml",
        "retarget_cfg": ROOT_DIR / "config" / "retarget" / "cmu1_pfp.yaml",
    },
    "zombie_walk": {
        "name": "Zombie Walk",
        "group": "Walking",
        "motion_cfg": ROOT_DIR / "config" / "motion" / "zombie_walk.yaml",
        "retarget_cfg": ROOT_DIR / "config" / "retarget" / "fair1_ppf.yaml",
    },
    "zombie_stride": {
        "name": "Zombie Stride",
        "group": "Walking",
        "motion_cfg": ROOT_DIR / "config" / "motion" / "zombie_stride.yaml",
        "retarget_cfg": ROOT_DIR / "config" / "retarget" / "fair1_ppf.yaml",
    },
}

ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
TORCHSERVE_REQUEST_TIMEOUT = 180

app = Flask(__name__, template_folder="templates", static_folder="static")
sessions = {}
sessions_lock = Lock()


def _set_session(session_id, **updates):
    with sessions_lock:
        sessions[session_id].update(updates)


def _read_yaml(path):
    with open(path, "r", encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def _write_yaml(path, payload):
    with open(path, "w", encoding="utf-8") as handle:
        yaml.safe_dump(payload, handle, sort_keys=False)


def _torchserve_status():
    try:
        response = requests.get("http://localhost:8080/ping", timeout=2)
    except requests.RequestException:
        return False, "TorchServe is not reachable at http://localhost:8080."

    if response.status_code >= 300:
        return False, f"TorchServe returned HTTP {response.status_code}."

    payload = response.json()
    status = payload.get("status", "Unknown")
    return status.lower() == "healthy", f"TorchServe status: {status}."


def _is_allowed_file(filename):
    return Path(filename).suffix.lower() in ALLOWED_EXTENSIONS


def _resize_for_pipeline(image):
    if np.max(image.shape[:2]) <= 1000:
        return image
    scale = 1000 / np.max(image.shape[:2])
    return cv2.resize(image, (round(scale * image.shape[1]), round(scale * image.shape[0])))


def _load_upload_image(path):
    with Image.open(path) as pil_image:
        pil_image = ImageOps.exif_transpose(pil_image)
        image = np.asarray(pil_image)

    if image.ndim == 2:
        return image
    if image.ndim == 3 and image.shape[2] == 3:
        return cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
    if image.ndim == 3 and image.shape[2] == 4:
        return cv2.cvtColor(image, cv2.COLOR_RGBA2BGRA)
    raise RuntimeError(f"Unsupported uploaded image shape: {image.shape}")


def _detect_bbox(image):
    img_bytes = cv2.imencode(".png", image)[1].tobytes()
    response = requests.post(
        "http://localhost:8080/predictions/drawn_humanoid_detector",
        files={"data": img_bytes},
        verify=False,
        timeout=TORCHSERVE_REQUEST_TIMEOUT,
    )
    if response is None or response.status_code >= 300:
        raise RuntimeError(f"Failed to detect character. Response: {response}")

    detection_results = json.loads(response.content)
    if isinstance(detection_results, dict) and detection_results.get("code") == 404:
        raise RuntimeError(
            "Character detector model not found. Check model-store setup."
        )
    if not detection_results:
        raise RuntimeError("No character was detected in the uploaded image.")

    detection_results.sort(key=lambda item: item["score"], reverse=True)
    bbox = np.array(detection_results[0]["bbox"])
    left, top, right, bottom = [round(value) for value in bbox]
    return {
        "left": max(left, 0),
        "top": max(top, 0),
        "right": max(right, left + 1),
        "bottom": max(bottom, top + 1),
    }


def _pose_on_crop(cropped):
    payload = {"data": cv2.imencode(".png", cropped)[1].tobytes()}
    response = requests.post(
        "http://localhost:8080/predictions/drawn_humanoid_pose_estimator",
        files=payload,
        verify=False,
        timeout=TORCHSERVE_REQUEST_TIMEOUT,
    )
    if response is None or response.status_code >= 300:
        raise RuntimeError(f"Failed to estimate joints. Response: {response}")

    pose_results = json.loads(response.content)
    if isinstance(pose_results, dict) and pose_results.get("code") == 404:
        raise RuntimeError(
            "Pose estimator model not found. Check model-store setup."
        )
    if len(pose_results) != 1:
        raise RuntimeError(
            f"Expected exactly one skeleton in the crop, found {len(pose_results)}."
        )
    return np.array(pose_results[0]["keypoints"])[:, :2]


def _build_skeleton_from_keypoints(keypoints):
    rounded = lambda values: [round(value) for value in values]
    return [
        {"loc": rounded((keypoints[11] + keypoints[12]) / 2), "name": "root", "parent": None},
        {"loc": rounded((keypoints[11] + keypoints[12]) / 2), "name": "hip", "parent": "root"},
        {"loc": rounded((keypoints[5] + keypoints[6]) / 2), "name": "torso", "parent": "hip"},
        {"loc": rounded(keypoints[0]), "name": "neck", "parent": "torso"},
        {"loc": rounded(keypoints[6]), "name": "right_shoulder", "parent": "torso"},
        {"loc": rounded(keypoints[8]), "name": "right_elbow", "parent": "right_shoulder"},
        {"loc": rounded(keypoints[10]), "name": "right_hand", "parent": "right_elbow"},
        {"loc": rounded(keypoints[5]), "name": "left_shoulder", "parent": "torso"},
        {"loc": rounded(keypoints[7]), "name": "left_elbow", "parent": "left_shoulder"},
        {"loc": rounded(keypoints[9]), "name": "left_hand", "parent": "left_elbow"},
        {"loc": rounded(keypoints[12]), "name": "right_hip", "parent": "root"},
        {"loc": rounded(keypoints[14]), "name": "right_knee", "parent": "right_hip"},
        {"loc": rounded(keypoints[16]), "name": "right_foot", "parent": "right_knee"},
        {"loc": rounded(keypoints[11]), "name": "left_hip", "parent": "root"},
        {"loc": rounded(keypoints[13]), "name": "left_knee", "parent": "left_hip"},
        {"loc": rounded(keypoints[15]), "name": "left_foot", "parent": "left_knee"},
    ]


def _draw_joint_overlay(texture_path, skeleton, output_path):
    overlay = cv2.imread(str(texture_path), cv2.IMREAD_UNCHANGED)
    if overlay is None:
        return

    if overlay.ndim == 2:
        color_overlay = cv2.cvtColor(overlay, cv2.COLOR_GRAY2BGR)
    elif overlay.ndim == 3 and overlay.shape[2] == 1:
        color_overlay = cv2.cvtColor(overlay, cv2.COLOR_GRAY2BGR)
    elif overlay.ndim == 3 and overlay.shape[2] == 4:
        color_overlay = cv2.cvtColor(overlay, cv2.COLOR_BGRA2BGR)
    else:
        color_overlay = overlay.copy()

    joints_by_name = {joint["name"]: joint for joint in skeleton}
    for joint in skeleton:
        parent_name = joint["parent"]
        if parent_name and parent_name in joints_by_name:
            x1, y1 = joints_by_name[parent_name]["loc"]
            x2, y2 = joint["loc"]
            cv2.line(color_overlay, (x1, y1), (x2, y2), (20, 52, 90), 3)

    for joint in skeleton:
        x, y = joint["loc"]
        cv2.circle(color_overlay, (int(x), int(y)), 6, (255, 255, 255), -1)
        cv2.circle(color_overlay, (int(x), int(y)), 4, (20, 52, 90), -1)

    cv2.imwrite(str(output_path), color_overlay)


def _generate_annotations(session_id, bbox):
    session = sessions[session_id]
    session_dir = Path(session["dir"])
    image_path = session_dir / "image.png"
    image = _ensure_bgr_image(cv2.imread(str(image_path), cv2.IMREAD_UNCHANGED))
    if image is None:
        raise RuntimeError("Session image is missing.")

    left = int(np.clip(bbox["left"], 0, image.shape[1] - 1))
    top = int(np.clip(bbox["top"], 0, image.shape[0] - 1))
    right = int(np.clip(bbox["right"], left + 1, image.shape[1]))
    bottom = int(np.clip(bbox["bottom"], top + 1, image.shape[0]))
    bbox = {"left": left, "top": top, "right": right, "bottom": bottom}

    _write_yaml(session_dir / "bounding_box.yaml", bbox)

    cropped = image[top:bottom, left:right]
    if cropped.size == 0:
        raise RuntimeError("Bounding box is empty. Resize it to fit one character.")

    cv2.imwrite(str(session_dir / "crop.png"), cropped)

    mask = segment(cropped)
    keypoints = _pose_on_crop(cropped)
    skeleton = _build_skeleton_from_keypoints(keypoints)

    char_cfg = {"skeleton": skeleton, "height": cropped.shape[0], "width": cropped.shape[1]}
    _write_yaml(session_dir / "char_cfg.yaml", char_cfg)

    cropped = _ensure_bgr_image(cropped)
    texture = cv2.cvtColor(cropped, cv2.COLOR_BGR2BGRA)
    cv2.imwrite(str(session_dir / "texture.png"), texture)
    cv2.imwrite(str(session_dir / "mask.png"), mask)
    _draw_joint_overlay(session_dir / "texture.png", skeleton, session_dir / "joint_overlay.png")

    _set_session(
        session_id,
        bbox=bbox,
        status="annotated",
        message="Character crop, mask, and joints are ready.",
    )


def _decode_data_url_image(data_url):
    if "," not in data_url:
        raise RuntimeError("Invalid image payload.")
    encoded = data_url.split(",", 1)[1]
    image_bytes = base64.b64decode(encoded)
    array = np.frombuffer(image_bytes, dtype=np.uint8)
    return cv2.imdecode(array, cv2.IMREAD_UNCHANGED)


def _save_mask(session_id, data_url):
    session_dir = Path(sessions[session_id]["dir"])
    mask = _decode_data_url_image(data_url)
    if mask is None:
        raise RuntimeError("Could not decode the edited mask.")
    mask = _ensure_grayscale_image(mask)
    mask = np.where(mask > 127, 255, 0).astype(np.uint8)
    cv2.imwrite(str(session_dir / "mask.png"), mask)
    _set_session(session_id, status="mask_saved", message="Mask changes saved.")


def _save_joints(session_id, skeleton):
    session_dir = Path(sessions[session_id]["dir"])
    char_cfg_path = session_dir / "char_cfg.yaml"
    char_cfg = _read_yaml(char_cfg_path)
    for joint in skeleton:
        joint["loc"][0] = round(joint["loc"][0])
        joint["loc"][1] = round(joint["loc"][1])
    char_cfg["skeleton"] = skeleton
    _write_yaml(char_cfg_path, char_cfg)
    _draw_joint_overlay(session_dir / "texture.png", skeleton, session_dir / "joint_overlay.png")
    _set_session(session_id, status="joints_saved", message="Joint changes saved.")


def _session_payload(session_id):
    session = dict(sessions[session_id])
    session_dir = Path(session["dir"])
    payload = {
        "id": session["id"],
        "status": session.get("status", "new"),
        "message": session.get("message", ""),
        "bbox": session.get("bbox"),
        "render_motion": session.get("render_motion"),
        "fix_command": f"python fix_annotations.py web_outputs/{session_id}",
        "motions": [
            {"key": key, "name": value["name"], "group": value["group"]}
            for key, value in MOTIONS.items()
        ],
    }

    files = {}
    for name in ("image.png", "crop.png", "texture.png", "mask.png", "joint_overlay.png", "video.gif"):
        if (session_dir / name).exists():
            files[name] = f"/outputs/{session_id}/{name}"
    payload["files"] = files

    image = cv2.imread(str(session_dir / "image.png"), cv2.IMREAD_UNCHANGED)
    if image is not None:
        payload["image_size"] = {"width": int(image.shape[1]), "height": int(image.shape[0])}

    char_cfg_path = session_dir / "char_cfg.yaml"
    if char_cfg_path.exists():
        payload["char_cfg"] = _read_yaml(char_cfg_path)

    return payload


def _render_animation(session_id, motion_key):
    try:
        session_dir = Path(sessions[session_id]["dir"])
        motion = MOTIONS[motion_key]
        _set_session(
            session_id,
            status="rendering",
            message=f"Rendering {motion['name']}.",
            render_motion=motion_key,
        )
        annotations_to_animation(
            str(session_dir),
            str(motion["motion_cfg"]),
            str(motion["retarget_cfg"]),
        )
        _set_session(session_id, status="complete", message="Animation is ready.")
    except Exception as exc:
        message = "".join(traceback.format_exception_only(type(exc), exc)).strip()
        _set_session(session_id, status="error", message=message)


@app.errorhandler(Exception)
def handle_unexpected_error(exc):
    if isinstance(exc, HTTPException):
        return exc
    if request.path.startswith("/api/"):
        app.logger.exception("Unhandled API error on %s", request.path)
        message = "".join(traceback.format_exception_only(type(exc), exc)).strip()
        return jsonify({"error": message or "Unexpected server error."}), 500
    raise exc


@app.route("/")
def index():
    motion_options = {
        key: {"name": value["name"], "group": value["group"]}
        for key, value in MOTIONS.items()
    }
    return render_template("web_app.html", motions=motion_options)


@app.route("/api/health")
def api_health():
    ok, message = _torchserve_status()
    return jsonify({"ok": ok, "message": message})


@app.route("/api/studio/session", methods=["POST"])
def create_session():
    upload = request.files.get("drawing")
    if upload is None or upload.filename == "":
        return jsonify({"error": "Choose an image first."}), 400
    if not _is_allowed_file(upload.filename):
        return jsonify({"error": "Use PNG, JPG, JPEG, or WEBP."}), 400

    ok, message = _torchserve_status()
    if not ok:
        return jsonify({"error": f"{message} Start local TorchServe first."}), 400

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = Path(secure_filename(upload.filename)).stem or "drawing"
    session_id = f"{timestamp}_{base_name}_{uuid.uuid4().hex[:8]}"
    session_dir = UPLOAD_ROOT / session_id
    session_dir.mkdir(parents=True, exist_ok=True)

    upload_path = session_dir / "upload_raw.png"
    upload.save(upload_path)
    image = _load_upload_image(upload_path)
    if image is None:
        return jsonify({"error": "Could not read the uploaded image."}), 400

    image = _resize_for_pipeline(image)
    cv2.imwrite(str(session_dir / "image.png"), image)

    bbox = _detect_bbox(image)
    _write_yaml(session_dir / "bounding_box.yaml", bbox)

    with sessions_lock:
        sessions[session_id] = {
            "id": session_id,
            "dir": str(session_dir),
            "status": "detected",
            "message": "Character detected. Adjust the box if needed.",
            "bbox": bbox,
            "render_motion": "dab",
        }

    return jsonify(_session_payload(session_id))


@app.route("/api/studio/session/<session_id>")
def get_session(session_id):
    with sessions_lock:
        if session_id not in sessions:
            return jsonify({"error": "Session not found."}), 404
    return jsonify(_session_payload(session_id))


@app.route("/api/studio/session/<session_id>/bbox", methods=["POST"])
def save_bbox(session_id):
    with sessions_lock:
        if session_id not in sessions:
            return jsonify({"error": "Session not found."}), 404

    bbox = request.get_json(silent=True) or {}
    try:
        _generate_annotations(session_id, bbox)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(_session_payload(session_id))


@app.route("/api/studio/session/<session_id>/mask", methods=["POST"])
def save_mask(session_id):
    with sessions_lock:
        if session_id not in sessions:
            return jsonify({"error": "Session not found."}), 404

    payload = request.get_json(silent=True) or {}
    data_url = payload.get("mask")
    if not data_url:
        return jsonify({"error": "Edited mask is missing."}), 400

    try:
        _save_mask(session_id, data_url)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(_session_payload(session_id))


@app.route("/api/studio/session/<session_id>/joints", methods=["POST"])
def save_joints(session_id):
    with sessions_lock:
        if session_id not in sessions:
            return jsonify({"error": "Session not found."}), 404

    payload = request.get_json(silent=True) or {}
    skeleton = payload.get("skeleton")
    if not skeleton:
        return jsonify({"error": "Joint data is missing."}), 400

    try:
        _save_joints(session_id, skeleton)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(_session_payload(session_id))


@app.route("/api/studio/session/<session_id>/render", methods=["POST"])
def render_session(session_id):
    with sessions_lock:
        if session_id not in sessions:
            return jsonify({"error": "Session not found."}), 404

    payload = request.get_json(silent=True) or {}
    motion_key = payload.get("motion", "dab")
    if motion_key not in MOTIONS:
        return jsonify({"error": "Unknown motion selected."}), 400

    worker = Thread(target=_render_animation, args=(session_id, motion_key), daemon=True)
    worker.start()
    _set_session(session_id, render_motion=motion_key)
    return jsonify(_session_payload(session_id))


@app.route("/outputs/<session_id>/<path:filename>")
def outputs(session_id, filename):
    session_dir = UPLOAD_ROOT / session_id
    return send_from_directory(session_dir, filename)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
