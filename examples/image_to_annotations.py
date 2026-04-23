# Copyright (c) Meta Platforms, Inc. and affiliates.
# This source code is licensed under the MIT license found in the
# LICENSE file in the root directory of this source tree.

import sys
import requests
import cv2
import json
import numpy as np
from skimage import measure
from scipy import ndimage
from pathlib import Path
import yaml
import logging


def _ensure_bgr_image(img: np.ndarray) -> np.ndarray:
    if img is None:
        raise RuntimeError('Image is missing.')
    if img.ndim == 2:
        return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    if img.ndim == 3 and img.shape[2] == 1:
        return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    if img.ndim == 3 and img.shape[2] == 4:
        return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
    if img.ndim == 3 and img.shape[2] == 3:
        return img
    raise RuntimeError(f'Unsupported image shape for segmentation: {img.shape}')


def _ensure_grayscale_image(img: np.ndarray) -> np.ndarray:
    if img is None:
        raise RuntimeError('Image is missing.')
    if img.ndim == 2:
        return img
    if img.ndim == 3 and img.shape[2] == 1:
        return img[:, :, 0]
    if img.ndim == 3 and img.shape[2] == 3:
        return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    if img.ndim == 3 and img.shape[2] == 4:
        return cv2.cvtColor(img, cv2.COLOR_BGRA2GRAY)
    raise RuntimeError(f'Unsupported image shape for grayscale conversion: {img.shape}')


def image_to_annotations(img_fn: str, out_dir: str) -> None:
    """
    Given the RGB image located at img_fn, runs detection, segmentation, and pose estimation for drawn character within it.
    Crops the image and saves texture, mask, and character config files necessary for animation. Writes to out_dir.

    Params:
        img_fn: path to RGB image
        out_dir: directory where outputs will be saved
    """

    # create output directory
    outdir = Path(out_dir)
    outdir.mkdir(exist_ok=True)

    # read image
    img = _ensure_bgr_image(cv2.imread(img_fn, cv2.IMREAD_UNCHANGED))

    # copy the original image into the output_dir
    cv2.imwrite(str(outdir/'image.png'), img)

    # ensure it's rgb
    if len(img.shape) != 3:
        msg = f'image must have 3 channels (rgb). Found {len(img.shape)}'
        logging.critical(msg)
        assert False, msg

    # resize if needed
    if np.max(img.shape) > 1000:
        scale = 1000 / np.max(img.shape)
        img = cv2.resize(img, (round(scale * img.shape[1]), round(scale * img.shape[0])))

    # convert to bytes and send to torchserve
    img_b = cv2.imencode('.png', img)[1].tobytes()
    request_data = {'data': img_b}
    resp = requests.post("http://localhost:8080/predictions/drawn_humanoid_detector", files=request_data, verify=False)
    if resp is None or resp.status_code >= 300:
        raise Exception(f"Failed to get bounding box, please check if the 'docker_torchserve' is running and healthy, resp: {resp}")

    detection_results = json.loads(resp.content)

    # error check detection_results
    if isinstance(detection_results, dict) and 'code' in detection_results.keys() and detection_results['code'] == 404:
        assert False, f'Error performing detection. Check that drawn_humanoid_detector.mar was properly downloaded. Response: {detection_results}'

    # order results by score, descending
    detection_results.sort(key=lambda x: x['score'], reverse=True)

    # if no drawn humanoids detected, abort
    if len(detection_results) == 0:
        msg = 'Could not detect any drawn humanoids in the image. Aborting'
        logging.critical(msg)
        assert False, msg

    # otherwise, report # detected and score of highest.
    msg = f'Detected {len(detection_results)} humanoids in image. Using detection with highest score {detection_results[0]["score"]}.'
    logging.info(msg)

    # calculate the coordinates of the character bounding box
    bbox = np.array(detection_results[0]['bbox'])
    l, t, r, b = [round(x) for x in bbox]

    # dump the bounding box results to file
    with open(str(outdir/'bounding_box.yaml'), 'w') as f:
        yaml.dump({
            'left': l,
            'top': t,
            'right': r,
            'bottom': b
        }, f)

    # crop the image
    cropped = _ensure_bgr_image(img[t:b, l:r])

    # get segmentation mask
    mask = segment(cropped)

    # send cropped image to pose estimator
    data_file = {'data': cv2.imencode('.png', cropped)[1].tobytes()}
    resp = requests.post("http://localhost:8080/predictions/drawn_humanoid_pose_estimator", files=data_file, verify=False)
    if resp is None or resp.status_code >= 300:
        raise Exception(f"Failed to get skeletons, please check if the 'docker_torchserve' is running and healthy, resp: {resp}")

    pose_results = json.loads(resp.content)

    # error check pose_results
    if isinstance(pose_results, dict) and 'code' in pose_results.keys() and pose_results['code'] == 404:
        assert False, f'Error performing pose estimation. Check that drawn_humanoid_pose_estimator.mar was properly downloaded. Response: {pose_results}'

    # if no skeleton detected, abort
    if len(pose_results) == 0:
        msg = 'Could not detect any skeletons within the character bounding box. Expected exactly 1. Aborting.'
        logging.critical(msg)
        assert False, msg

    # if more than one skeleton detected,
    if 1 < len(pose_results):
        msg = f'Detected {len(pose_results)} skeletons with the character bounding box. Expected exactly 1. Aborting.'
        logging.critical(msg)
        assert False, msg

    # get x y coordinates of detection joint keypoints
    kpts = np.array(pose_results[0]['keypoints'])[:, :2]

    # use them to build character skeleton rig
    skeleton = []
    skeleton.append({'loc' : [round(x) for x in (kpts[11]+kpts[12])/2], 'name': 'root'          , 'parent': None})
    skeleton.append({'loc' : [round(x) for x in (kpts[11]+kpts[12])/2], 'name': 'hip'           , 'parent': 'root'})
    skeleton.append({'loc' : [round(x) for x in (kpts[5]+kpts[6])/2  ], 'name': 'torso'         , 'parent': 'hip'})
    skeleton.append({'loc' : [round(x) for x in  kpts[0]             ], 'name': 'neck'          , 'parent': 'torso'})
    skeleton.append({'loc' : [round(x) for x in  kpts[6]             ], 'name': 'right_shoulder', 'parent': 'torso'})
    skeleton.append({'loc' : [round(x) for x in  kpts[8]             ], 'name': 'right_elbow'   , 'parent': 'right_shoulder'})
    skeleton.append({'loc' : [round(x) for x in  kpts[10]            ], 'name': 'right_hand'    , 'parent': 'right_elbow'})
    skeleton.append({'loc' : [round(x) for x in  kpts[5]             ], 'name': 'left_shoulder' , 'parent': 'torso'})
    skeleton.append({'loc' : [round(x) for x in  kpts[7]             ], 'name': 'left_elbow'    , 'parent': 'left_shoulder'})
    skeleton.append({'loc' : [round(x) for x in  kpts[9]             ], 'name': 'left_hand'     , 'parent': 'left_elbow'})
    skeleton.append({'loc' : [round(x) for x in  kpts[12]            ], 'name': 'right_hip'     , 'parent': 'root'})
    skeleton.append({'loc' : [round(x) for x in  kpts[14]            ], 'name': 'right_knee'    , 'parent': 'right_hip'})
    skeleton.append({'loc' : [round(x) for x in  kpts[16]            ], 'name': 'right_foot'    , 'parent': 'right_knee'})
    skeleton.append({'loc' : [round(x) for x in  kpts[11]            ], 'name': 'left_hip'      , 'parent': 'root'})
    skeleton.append({'loc' : [round(x) for x in  kpts[13]            ], 'name': 'left_knee'     , 'parent': 'left_hip'})
    skeleton.append({'loc' : [round(x) for x in  kpts[15]            ], 'name': 'left_foot'     , 'parent': 'left_knee'})

    # create the character config dictionary
    char_cfg = {'skeleton': skeleton, 'height': cropped.shape[0], 'width': cropped.shape[1]}

    # convert texture to RGBA and save
    cropped = cv2.cvtColor(_ensure_bgr_image(cropped), cv2.COLOR_BGR2BGRA)
    cv2.imwrite(str(outdir/'texture.png'), cropped)

    # save mask
    cv2.imwrite(str(outdir/'mask.png'), mask)

    # dump character config to yaml
    with open(str(outdir/'char_cfg.yaml'), 'w') as f:
        yaml.dump(char_cfg, f)

    # create joint viz overlay for inspection purposes
    joint_overlay = cropped.copy()
    for joint in skeleton:
        x, y = joint['loc']
        name = joint['name']
        cv2.circle(joint_overlay, (int(x), int(y)), 5, (0, 0, 0), 5)
        cv2.putText(joint_overlay, name, (int(x), int(y+15)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, 2)
    cv2.imwrite(str(outdir/'joint_overlay.png'), joint_overlay)


def segment(img: np.ndarray):
    img = _ensure_bgr_image(img)
    color_img = img.copy()
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Boost line visibility while still handling colorful fills.
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    min_channel = np.min(img, axis=2)
    gray = cv2.min(gray, min_channel)

    adaptive = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 81, 6
    )
    _, otsu = cv2.threshold(
        gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
    )

    # White-paper drawings often fail when the body fill is light but the head is bold.
    # Estimate the paper color from the image border and keep pixels that differ from it.
    h, w = img.shape[:2]
    border = np.concatenate(
        [
            img[0, :, :],
            img[-1, :, :],
            img[:, 0, :],
            img[:, -1, :],
        ],
        axis=0,
    )
    paper_color = np.median(border, axis=0).astype(np.float32)
    color_distance = np.linalg.norm(img.astype(np.float32) - paper_color, axis=2)
    color_distance = cv2.GaussianBlur(color_distance.astype(np.float32), (5, 5), 0)
    color_threshold = max(12.0, float(np.percentile(color_distance, 72)))
    color_mask = np.where(color_distance > color_threshold, 255, 0).astype(np.uint8)

    binary_mask = cv2.bitwise_or(adaptive, otsu)
    binary_mask = cv2.bitwise_or(binary_mask, color_mask)

    # Merge broken strokes and remove tiny background specks.
    close_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    open_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    bridge_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    binary_mask = cv2.morphologyEx(binary_mask, cv2.MORPH_CLOSE, close_kernel, iterations=2)
    binary_mask = cv2.morphologyEx(binary_mask, cv2.MORPH_OPEN, open_kernel, iterations=1)

    # Keep a lighter-weight stroke mask around so thin line drawings do not
    # get converted into chunky filled silhouettes.
    stroke_mask = cv2.dilate(binary_mask, open_kernel, iterations=1)
    stroke_mask = cv2.morphologyEx(stroke_mask, cv2.MORPH_CLOSE, open_kernel, iterations=1)

    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(stroke_mask, 8)
    if num_labels > 1:
        largest_component = int(np.max(stats[1:, cv2.CC_STAT_AREA]))
        stroke_keep_threshold = max(24, int(largest_component * 0.015))
        filtered_strokes = np.zeros_like(stroke_mask)
        for label_idx in range(1, num_labels):
            if stats[label_idx, cv2.CC_STAT_AREA] >= stroke_keep_threshold:
                filtered_strokes[labels == label_idx] = 255
        stroke_mask = filtered_strokes

    binary_mask = cv2.dilate(binary_mask, bridge_kernel, iterations=1)

    # Flood-fill from the borders to isolate true foreground regions.
    flood_mask = np.zeros([binary_mask.shape[0] + 2, binary_mask.shape[1] + 2], np.uint8)
    flood_mask[1:-1, 1:-1] = binary_mask.copy()
    background = np.full(binary_mask.shape, 255, np.uint8)

    for x in range(0, w, 8):
        cv2.floodFill(background, flood_mask, (x, 0), 0)
        cv2.floodFill(background, flood_mask, (x, h - 1), 0)
    for y in range(0, h, 8):
        cv2.floodFill(background, flood_mask, (0, y), 0)
        cv2.floodFill(background, flood_mask, (w - 1, y), 0)

    background[0, :] = 0
    background[-1, :] = 0
    background[:, 0] = 0
    background[:, -1] = 0

    candidate = cv2.bitwise_not(background)
    candidate = np.where(candidate > 0, 1, 0).astype(np.uint8)

    # Merge all meaningful contours instead of keeping only the single largest one.
    contours = measure.find_contours(candidate, 0.0)
    if len(contours) == 0:
        msg = 'Found no contours within image'
        logging.critical(msg)
        assert False, msg

    contour_masks = []
    contour_sizes = []
    for contour in contours:
        contour_mask = np.zeros(candidate.shape, np.uint8)
        contour_xy = np.stack((contour[:, 1], contour[:, 0]), axis=1)
        cv2.fillPoly(contour_mask, [np.int32(contour_xy)], 1)
        size = int(np.count_nonzero(contour_mask))
        contour_masks.append(contour_mask)
        contour_sizes.append(size)

    largest = max(contour_sizes)
    size_threshold = max(48, int(largest * 0.04))
    merged = np.zeros(candidate.shape, np.uint8)
    for contour_mask, size in zip(contour_masks, contour_sizes):
        if size >= size_threshold:
            merged = np.maximum(merged, contour_mask)

    # Also keep contours that are close to the main body, which helps recover hands/legs.
    if np.count_nonzero(merged) > 0:
        merged_dilated = cv2.dilate(merged, bridge_kernel, iterations=3)
        for contour_mask, size in zip(contour_masks, contour_sizes):
            if size < size_threshold and np.any((merged_dilated > 0) & (contour_mask > 0)):
                merged = np.maximum(merged, contour_mask)

    # If limbs are close but disconnected, bridge them before filling holes.
    merged = cv2.dilate(merged, bridge_kernel, iterations=1)
    merged = cv2.morphologyEx(merged, cv2.MORPH_CLOSE, bridge_kernel, iterations=2)

    mask = ndimage.binary_fill_holes(merged).astype(np.uint8)
    mask = cv2.erode(mask, open_kernel, iterations=1)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, close_kernel, iterations=2)

    # Trim bright low-saturation fringe near the silhouette edge, which often
    # comes from white outlines/glow around the character.
    edge_core = cv2.erode(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)), iterations=1)
    edge_band = (mask > 0) & (edge_core == 0)
    hsv = cv2.cvtColor(color_img, cv2.COLOR_BGR2HSV)
    bright_low_sat = (hsv[:, :, 1] < 40) & (hsv[:, :, 2] > 215)
    mask[edge_band & bright_low_sat] = 0

    mask = ndimage.binary_fill_holes(mask).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, open_kernel, iterations=1)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, close_kernel, iterations=1)

    # For sparse outline drawings, the filled mask can over-expand dramatically.
    # In that case, prefer the stroke-preserving version instead of filling the
    # interior empty space.
    filled_area = int(np.count_nonzero(mask))
    stroke_binary = (stroke_mask > 0).astype(np.uint8)
    stroke_area = int(np.count_nonzero(stroke_binary))
    line_art_mask = cv2.morphologyEx(stroke_binary, cv2.MORPH_CLOSE, open_kernel, iterations=1)
    line_art_mask = cv2.dilate(line_art_mask, open_kernel, iterations=1)
    line_art_mask = cv2.morphologyEx(line_art_mask, cv2.MORPH_OPEN, open_kernel, iterations=1)

    coords = np.column_stack(np.where(stroke_binary > 0))
    if len(coords) > 0:
        min_y, min_x = coords.min(axis=0)
        max_y, max_x = coords.max(axis=0)
        bbox_area = max(1, (max_y - min_y + 1) * (max_x - min_x + 1))
        stroke_occupancy = stroke_area / bbox_area
    else:
        stroke_occupancy = 1.0

    expansion_ratio = filled_area / max(stroke_area, 1)
    is_line_art = stroke_area > 0 and stroke_occupancy < 0.33 and expansion_ratio > 1.65
    final_mask = line_art_mask if is_line_art else mask
    final_mask = 255 * final_mask.astype(np.uint8)

    return final_mask


if __name__ == '__main__':
    log_dir = Path('./logs')
    log_dir.mkdir(exist_ok=True, parents=True)
    logging.basicConfig(filename=f'{log_dir}/log.txt', level=logging.DEBUG)

    img_fn = sys.argv[1]
    out_dir = sys.argv[2]
    image_to_annotations(img_fn, out_dir)
