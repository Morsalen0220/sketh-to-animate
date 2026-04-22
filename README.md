# Animated Drawings

This local setup turns a character drawing into an animated GIF.

This repo is configured to run in two ways:

1. Browser UI
2. Command line

For most use cases, the browser UI is the easiest option.

## What This Repo Contains

- `examples/web_app.py`
  Local browser UI
- `examples/image_to_animation.py`
  Image -> annotations -> animation
- `examples/image_to_annotations.py`
  Image -> mask + joints + character config
- `examples/annotations_to_animation.py`
  Existing annotations -> animation
- `examples/fix_annotations.py`
  Joint fixing tool
- `torchserve/`
  Local TorchServe config and model files

## Requirements

You need these before running your own image:

1. Windows PowerShell
2. Python virtual environment in `venv`
3. Java installed
4. TorchServe model files inside `torchserve/model-store`

These model files must exist:

- `torchserve/model-store/drawn_humanoid_detector.mar`
- `torchserve/model-store/drawn_humanoid_pose_estimator.mar`

## Clean Install

If this project is already set up on your machine, you can skip to `Daily Start`.

### 1. Go to the project folder

```powershell
cd "D:\my ai\skethc anything\AnimatedDrawings"
```

### 2. Create the virtual environment

```powershell
py -3.10 -m venv venv
```

### 3. Activate the virtual environment

```powershell
.\venv\Scripts\Activate.ps1
```

### 4. Install the project

```powershell
pip install -U pip
pip install -e .
```

### 5. Install Java

Install Java 17. This local setup has been working with:

```text
C:\Program Files\Eclipse Adoptium\jre-17.0.18.8-hotspot\bin
```

If your Java is installed somewhere else, update the path in the TorchServe start command.

### 6. Check model files

Make sure these exist:

```text
torchserve/model-store/drawn_humanoid_detector.mar
torchserve/model-store/drawn_humanoid_pose_estimator.mar
```

## Daily Start

Use these steps every time you want to run the browser app.

### Terminal 1: Start TorchServe

```powershell
cd "D:\my ai\skethc anything\AnimatedDrawings\torchserve"
$env:Path = "C:\Program Files\Eclipse Adoptium\jre-17.0.18.8-hotspot\bin;$env:Path"
..\venv\Scripts\torchserve.exe --start --ts-config config.local.properties --foreground --disable-token-auth
```

Do not start TorchServe twice.

### Terminal 2: Check TorchServe health

```powershell
cd "D:\my ai\skethc anything\AnimatedDrawings"
curl http://localhost:8080/ping
```

Healthy response:

```json
{
  "status": "Healthy"
}
```

### Terminal 3: Start the browser UI

```powershell
cd "D:\my ai\skethc anything\AnimatedDrawings\examples"
..\venv\Scripts\python.exe web_app.py
```

Open:

```text
http://127.0.0.1:5000
```

## Browser Workflow

1. Click `Choose Image`
2. Select one drawing
3. Wait for character detection
4. Adjust the bounding box if needed
5. Save crop
6. Review the mask and joints
7. Choose a motion
8. Click `Animate`
9. Download the GIF

Each job is saved in:

```text
examples/web_outputs/<job_id>/
```

Usually that folder contains:

- `image.png`
- `crop.png`
- `texture.png`
- `mask.png`
- `joint_overlay.png`
- `char_cfg.yaml`
- `mvc_cfg.yaml`
- `video.gif`

## Command Line Usage

### Basic animation command

```powershell
cd "D:\my ai\skethc anything\AnimatedDrawings\examples"
python image_to_animation.py <image_path> <output_folder>
```

Example:

```powershell
python image_to_animation.py drawings/garlic.png garlic_out
```

Output:

```text
examples/garlic_out/video.gif
```

### With a specific motion

```powershell
python image_to_animation.py <image_path> <output_folder> <motion_cfg> <retarget_cfg>
```

Examples:

```powershell
python image_to_animation.py drawings/my.png my_wave_out config/motion/wave_hello.yaml config/retarget/fair1_ppf.yaml
python image_to_animation.py drawings/my.png my_zombie_out config/motion/zombie.yaml config/retarget/fair1_ppf.yaml
python image_to_animation.py drawings/my.png my_jacks_out config/motion/jumping_jacks.yaml config/retarget/cmu1_pfp.yaml
python image_to_animation.py drawings/my.png my_dance_out config/motion/jesse_dance.yaml config/retarget/mixamo_fff.yaml
```

## Available Motions

Included motions:

- `config/motion/cardio_burst.yaml`
- `config/motion/dab.yaml`
- `config/motion/dab_loop.yaml`
- `config/motion/groove.yaml`
- `config/motion/hello_big.yaml`
- `config/motion/hello_short.yaml`
- `config/motion/hop.yaml`
- `config/motion/jesse_dance.yaml`
- `config/motion/jumping.yaml`
- `config/motion/jumping_jacks.yaml`
- `config/motion/jump_pose.yaml`
- `config/motion/pose_pop.yaml`
- `config/motion/sway.yaml`
- `config/motion/wave_hello.yaml`
- `config/motion/zombie.yaml`
- `config/motion/zombie_shuffle.yaml`
- `config/motion/zombie_stomp.yaml`
- `config/motion/zombie_stride.yaml`
- `config/motion/zombie_walk.yaml`

## Fix Joints Manually

If the joints look wrong:

```powershell
cd "D:\my ai\skethc anything\AnimatedDrawings\examples"
python fix_annotations.py garlic_out
```

Open:

```text
http://127.0.0.1:5050
```

After fixing joints:

```powershell
python annotations_to_animation.py garlic_out
```

## Render From Existing Character Files

If you already have:

- `char_cfg.yaml`
- `mask.png`
- `texture.png`

Then you can render without re-running detection.

```powershell
cd "D:\my ai\skethc anything\AnimatedDrawings\examples"
python annotations_to_animation.py characters/char1
```

Or with a custom motion:

```powershell
python annotations_to_animation.py characters/char1 config/motion/wave_hello.yaml config/retarget/fair1_ppf.yaml
```

## Input Image Tips

For better results:

1. Use one character only
2. Use a plain or simple background
3. Keep the whole body visible
4. Keep arms and legs separated from the body if possible
5. PNG usually works best
6. Avoid big shadows and background decorations

## Troubleshooting

This section covers the problems that came up most often in this local setup.

### 1. `TorchServe is already running`

Reason:

Another TorchServe process is already using port `8080`.

Check health first:

```powershell
curl http://localhost:8080/ping
```

If it says `Healthy`, do not start TorchServe again.

### 2. `.model_server.pid` lock error

Example:

```text
PermissionError: ... .model_server.pid
```

Fix:

```powershell
Remove-Item "$env:LOCALAPPDATA\Temp\.model_server.pid" -Force -ErrorAction SilentlyContinue
```

Then start TorchServe again.

### 3. `Address already in use: bind`

Reason:

Old TorchServe or worker processes are still running.

Fix:

```powershell
Get-Process java -ErrorAction SilentlyContinue | Stop-Process -Force
Get-Process python -ErrorAction SilentlyContinue | Where-Object { $_.Path -like 'D:\my ai\skethc anything\AnimatedDrawings\venv*' } | Stop-Process -Force
Remove-Item "$env:LOCALAPPDATA\Temp\.model_server.pid" -Force -ErrorAction SilentlyContinue
```

Then restart TorchServe:

```powershell
cd "D:\my ai\skethc anything\AnimatedDrawings\torchserve"
$env:Path = "C:\Program Files\Eclipse Adoptium\jre-17.0.18.8-hotspot\bin;$env:Path"
..\venv\Scripts\torchserve.exe --start --ts-config config.local.properties --foreground --disable-token-auth
```

### 4. `TorchServe returned HTTP 500`

Reason:

TorchServe is running, but one or more model workers are unhealthy.

Check:

```powershell
curl http://localhost:8080/ping
```

If `500` comes back, do a clean restart:

```powershell
Get-Process java -ErrorAction SilentlyContinue | Stop-Process -Force
Get-Process python -ErrorAction SilentlyContinue | Where-Object { $_.Path -like 'D:\my ai\skethc anything\AnimatedDrawings\venv*' } | Stop-Process -Force
Remove-Item "$env:LOCALAPPDATA\Temp\.model_server.pid" -Force -ErrorAction SilentlyContinue
```

Start again:

```powershell
cd "D:\my ai\skethc anything\AnimatedDrawings\torchserve"
$env:Path = "C:\Program Files\Eclipse Adoptium\jre-17.0.18.8-hotspot\bin;$env:Path"
..\venv\Scripts\torchserve.exe --start --ts-config config.local.properties --foreground --disable-token-auth
```

### 5. Browser says `Failed to fetch`

Reason:

Usually one of these:

- `web_app.py` is not running
- TorchServe is not healthy
- the browser page is using an old app session after code changes

Check:

```powershell
curl http://127.0.0.1:5000/api/health
curl http://localhost:8080/ping
```

Then restart the web app:

```powershell
cd "D:\my ai\skethc anything\AnimatedDrawings\examples"
..\venv\Scripts\python.exe web_app.py
```

Refresh the browser after restart.

### 6. Crop step fails with OpenCV `Invalid number of channels`

Reason:

The crop or mask image came through in grayscale or with an unexpected channel count.

Fix:

Use the latest code in this repo, then fully restart the web app:

```powershell
cd "D:\my ai\skethc anything\AnimatedDrawings\examples"
..\venv\Scripts\python.exe web_app.py
```

Important:

- stop the old Flask process with `Ctrl+C`
- start it again
- create a new session in the browser

### 7. Crop step fails with shape mismatch

Example:

```text
operands could not be broadcast together with shapes (718,845) (845,718)
```

Reason:

An old web app process is still running, or an old session is being reused.

Fix:

```powershell
cd "D:\my ai\skethc anything\AnimatedDrawings\examples"
..\venv\Scripts\python.exe web_app.py
```

Then refresh the browser and create a new session.

### 8. Mask looks wrong or too much white area is selected

Reason:

The segmentation guessed background or outline as part of the character.

What to do:

1. Make the crop tighter around only the character
2. Try the image again in a new session
3. If needed, manually correct the mask in the browser UI

If the character has a bright white outline, try a tighter crop and a simpler background.

### 9. Character detection gets stuck

Reason:

TorchServe model warmup may be slow on first run.

What to do:

1. Wait a little longer on first request
2. Check TorchServe health
3. If it keeps hanging, restart TorchServe cleanly

### 10. `Token Authorization failed`

Reason:

TorchServe was started with token auth enabled.

Fix:

Start it with:

```powershell
..\venv\Scripts\torchserve.exe --start --ts-config config.local.properties --foreground --disable-token-auth
```

### 11. `PS D:\...>` command errors in PowerShell

Reason:

You pasted the PowerShell prompt itself.

Wrong:

```powershell
PS D:\my ai\skethc anything\AnimatedDrawings\torchserve> Remove-Item ...
```

Correct:

```powershell
Remove-Item "C:\Users\Apple\AppData\Local\Temp\.model_server.pid" -Force
```

Only paste the command, not the `PS D:\...>` prompt.

### 12. `/.well-known/... 404` or `/favicon.ico 404`

Reason:

Browser noise only.

This is not the main problem and can usually be ignored.

## Stop Everything

### Stop the browser app

In the `web_app.py` terminal:

```text
Ctrl+C
```

### Stop TorchServe

If normal stop works:

```powershell
cd "D:\my ai\skethc anything\AnimatedDrawings\torchserve"
..\venv\Scripts\torchserve.exe --stop
```

If normal stop fails, use the clean kill commands:

```powershell
Get-Process java -ErrorAction SilentlyContinue | Stop-Process -Force
Get-Process python -ErrorAction SilentlyContinue | Where-Object { $_.Path -like 'D:\my ai\skethc anything\AnimatedDrawings\venv*' } | Stop-Process -Force
Remove-Item "$env:LOCALAPPDATA\Temp\.model_server.pid" -Force -ErrorAction SilentlyContinue
```

## Fastest Daily Workflow

If everything is already installed:

### Terminal 1

```powershell
cd "D:\my ai\skethc anything\AnimatedDrawings\torchserve"
$env:Path = "C:\Program Files\Eclipse Adoptium\jre-17.0.18.8-hotspot\bin;$env:Path"
..\venv\Scripts\torchserve.exe --start --ts-config config.local.properties --foreground --disable-token-auth
```

### Terminal 2

```powershell
cd "D:\my ai\skethc anything\AnimatedDrawings\examples"
..\venv\Scripts\python.exe web_app.py
```

### Browser

```text
http://127.0.0.1:5000
```

## Final Notes

- The browser UI depends on TorchServe
- The command line tools also depend on TorchServe
- If TorchServe is not healthy, your own image will not animate
- After code changes, always restart `web_app.py`
- For weird session-specific issues, refresh the browser and create a new session
