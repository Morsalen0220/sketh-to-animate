# Copyright (c) Meta Platforms, Inc. and affiliates.
# This source code is licensed under the MIT license found in the
# LICENSE file in the root directory of this source tree.

import animated_drawings.render
import logging
from pathlib import Path
import sys
import yaml
from PIL import Image, ImageSequence
from pkg_resources import resource_filename


HORIZONTAL_TRAVEL_MOTIONS = {
    'zombie_walk',
    'zombie_stride',
    'zombie_shuffle',
}


def _fit_travel_motion_to_canvas(output_video_path: Path) -> None:
    with Image.open(output_video_path) as gif:
        frames = [frame.convert('RGBA') for frame in ImageSequence.Iterator(gif)]
        if not frames:
            return

        width, height = frames[0].size
        durations = [frame.info.get('duration', gif.info.get('duration', 40)) for frame in ImageSequence.Iterator(gif)]
        loop = gif.info.get('loop', 0)

        alpha_boxes = []
        max_subject_width = 1
        for frame in frames:
            alpha = frame.getchannel('A')
            bbox = alpha.getbbox()
            alpha_boxes.append(bbox)
            if bbox is not None:
                max_subject_width = max(max_subject_width, bbox[2] - bbox[0])

        travel_range = max(0, width - max_subject_width)
        adjusted_frames = []

        for idx, frame in enumerate(frames):
            bbox = alpha_boxes[idx]
            if bbox is None:
                adjusted_frames.append(frame)
                continue

            subject = frame.crop(bbox)
            progress = idx / max(1, len(frames) - 1)
            target_left = round(progress * travel_range)
            target_top = max(0, min(height - subject.height, bbox[1]))

            canvas = Image.new('RGBA', (width, height), (0, 0, 0, 0))
            canvas.alpha_composite(subject, (target_left, target_top))
            adjusted_frames.append(canvas)

        adjusted_frames[0].save(
            output_video_path,
            save_all=True,
            append_images=adjusted_frames[1:],
            duration=durations,
            loop=loop,
            disposal=2,
        )


def annotations_to_animation(char_anno_dir: str, motion_cfg_fn: str, retarget_cfg_fn: str):
    """
    Given a path to a directory with character annotations, a motion configuration file, and a retarget configuration file,
    creates an animation and saves it to {annotation_dir}/video.png
    """

    char_cfg_path = Path(char_anno_dir, 'char_cfg.yaml')
    with open(char_cfg_path, 'r', encoding='utf-8') as handle:
        char_cfg = yaml.safe_load(handle)

    char_width = max(1, int(char_cfg.get('width', 500)))
    char_height = max(1, int(char_cfg.get('height', 500)))
    aspect_ratio = char_width / char_height

    # Portrait characters look better with a taller output frame and a slightly closer camera.
    if aspect_ratio < 0.55:
        window_dimensions = [540, 760]
        camera_pos = [0.0, 0.86, 1.45]
        camera_fwd = [0.0, 0.72, 2.0]
    elif aspect_ratio < 0.8:
        window_dimensions = [560, 700]
        camera_pos = [0.0, 0.82, 1.55]
        camera_fwd = [0.0, 0.68, 2.0]
    else:
        window_dimensions = [640, 640]
        camera_pos = [0.0, 0.78, 1.7]
        camera_fwd = [0.0, 0.62, 2.0]

    # package character_cfg_fn, motion_cfg_fn, and retarget_cfg_fn
    animated_drawing_dict = {
        'character_cfg': str(char_cfg_path.resolve()),
        'motion_cfg': str(Path(motion_cfg_fn).resolve()),
        'retarget_cfg': str(Path(retarget_cfg_fn).resolve())
    }

    # create mvc config
    mvc_cfg = {
        'scene': {'ANIMATED_CHARACTERS': [animated_drawing_dict]},  # add the character to the scene
        'view': {
            'WINDOW_DIMENSIONS': window_dimensions,
            'CAMERA_POS': camera_pos,
            'CAMERA_FWD': camera_fwd,
        },
        'controller': {
            'MODE': 'video_render',  # 'video_render' or 'interactive'
            'OUTPUT_VIDEO_PATH': str(Path(char_anno_dir, 'video.gif').resolve())}  # set the output location
    }

    # write the new mvc config file out
    output_mvc_cfn_fn = str(Path(char_anno_dir, 'mvc_cfg.yaml'))
    with open(output_mvc_cfn_fn, 'w') as f:
        yaml.dump(dict(mvc_cfg), f)

    # render the video
    animated_drawings.render.start(output_mvc_cfn_fn)

    motion_name = Path(motion_cfg_fn).stem
    output_video_path = Path(char_anno_dir, 'video.gif')
    if motion_name in HORIZONTAL_TRAVEL_MOTIONS and output_video_path.exists():
        _fit_travel_motion_to_canvas(output_video_path)


if __name__ == '__main__':

    log_dir = Path('./logs')
    log_dir.mkdir(exist_ok=True, parents=True)
    logging.basicConfig(filename=f'{log_dir}/log.txt', level=logging.DEBUG)

    char_anno_dir = sys.argv[1]
    if len(sys.argv) > 2:
        motion_cfg_fn = sys.argv[2]
    else:
        motion_cfg_fn = resource_filename(__name__, 'config/motion/dab.yaml')
    if len(sys.argv) > 3:
        retarget_cfg_fn = sys.argv[3]
    else:
        retarget_cfg_fn = resource_filename(__name__, 'config/retarget/fair1_ppf.yaml')

    annotations_to_animation(char_anno_dir, motion_cfg_fn, retarget_cfg_fn)
