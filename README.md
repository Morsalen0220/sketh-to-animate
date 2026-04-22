# Animated Drawings

This project turns a character drawing into an animated GIF.

This local copy is set up to work in two ways:

1. Browser UI
2. Command line

The browser UI is the easiest option.

## Project Structure

- `examples/web_app.py`
  Local browser UI
- `examples/image_to_animation.py`
  Image -> annotations -> animation
- `examples/image_to_annotations.py`
  Image -> mask + joints + char config
- `examples/annotations_to_animation.py`
  Existing annotations -> animation
- `examples/fix_annotations.py`
  Joint fixing tool
- `torchserve/`
  Local TorchServe config and model files

## What You Need

Before running animation from your own image, these must be ready:

1. Python virtual environment
2. Java installed
3. TorchServe running on `http://localhost:8080`
4. Model files inside `torchserve/model-store`

## Current Important Files

These model files must exist:

- `torchserve/model-store/drawn_humanoid_detector.mar`
- `torchserve/model-store/drawn_humanoid_pose_estimator.mar`

## Start Everything

### 1. Open TorchServe

Open a PowerShell window:

```powershell
cd "D:\my ai\skethc anything\AnimatedDrawings\torchserve"
$env:Path = "C:\Program Files\Eclipse Adoptium\jre-17.0.18.8-hotspot\bin;$env:Path"
..\venv\Scripts\torchserve.exe --start --ts-config config.local.properties --foreground --disable-token-auth
```

Keep this window open.

### 2. Check TorchServe

Open another PowerShell window:

```powershell
cd "D:\my ai\skethc anything\AnimatedDrawings"
curl http://localhost:8080/ping
```

If it is working, you should see:

```json
{
  "status": "Healthy"
}
```

## Run in Browser

### Start the browser UI

Open another PowerShell window:

```powershell
cd "D:\my ai\skethc anything\AnimatedDrawings\examples"
..\venv\Scripts\python.exe web_app.py
```

Then open:

```text
http://127.0.0.1:5000
```

### Browser workflow

1. Click `Choose Image`
2. Select a drawing
3. Choose a motion
4. Click `Animate`
5. Wait for render to finish
6. Preview the GIF
7. Click `Download GIF`

### Browser output

Each render is saved inside:

```text
examples/web_outputs/<job_id>/
```

Inside that folder you will usually get:

- `image.png`
- `texture.png`
- `mask.png`
- `joint_overlay.png`
- `char_cfg.yaml`
- `mvc_cfg.yaml`
- `video.gif`

## Run from Command Line

### Basic command

Go to:

```powershell
cd "D:\my ai\skethc anything\AnimatedDrawings\examples"
```

Then run:

```powershell
python image_to_animation.py <image_path> <output_folder>
```

### Example

```powershell
python image_to_animation.py drawings/garlic.png garlic_out
```

Output:

```text
examples/garlic_out/video.gif
```

### Use your own image

If your image is in `examples/drawings/my.png`:

```powershell
python image_to_animation.py drawings/my.png my_out
```

Output:

```text
examples/my_out/video.gif
```

## Run with a Specific Motion

Default motion is `dab`.

Format:

```powershell
python image_to_animation.py <image_path> <output_folder> <motion_cfg> <retarget_cfg>
```

### Wave

```powershell
python image_to_animation.py drawings/my.png my_wave_out config/motion/wave_hello.yaml config/retarget/fair1_ppf.yaml
```

### Zombie

```powershell
python image_to_animation.py drawings/my.png my_zombie_out config/motion/zombie.yaml config/retarget/fair1_ppf.yaml
```

### Jumping

```powershell
python image_to_animation.py drawings/my.png my_jump_out config/motion/jumping.yaml config/retarget/fair1_ppf.yaml
```

### Jumping Jacks

```powershell
python image_to_animation.py drawings/my.png my_jacks_out config/motion/jumping_jacks.yaml config/retarget/cmu1_pfp.yaml
```

### Jesse Dance

```powershell
python image_to_animation.py drawings/my.png my_dance_out config/motion/jesse_dance.yaml config/retarget/mixamo_fff.yaml
```

## Available Motions

These motion configs are included:

- `config/motion/dab.yaml`
- `config/motion/jumping.yaml`
- `config/motion/jumping_jacks.yaml`
- `config/motion/wave_hello.yaml`
- `config/motion/zombie.yaml`
- `config/motion/jesse_dance.yaml`

## Fix Wrong Joints

If the result looks wrong, open the joint fixing tool.

Example:

```powershell
cd "D:\my ai\skethc anything\AnimatedDrawings\examples"
python fix_annotations.py garlic_out
```

Then open:

```text
http://127.0.0.1:5050
```

After editing the joints, render again:

```powershell
python annotations_to_animation.py garlic_out
```

## Render from Existing Character Files

If you already have:

- `char_cfg.yaml`
- `mask.png`
- `texture.png`

Then you can render animation without running image detection again.

Example:

```powershell
cd "D:\my ai\skethc anything\AnimatedDrawings\examples"
python annotations_to_animation.py characters/char1
```

Or with a custom motion:

```powershell
python annotations_to_animation.py characters/char1 config/motion/wave_hello.yaml config/retarget/fair1_ppf.yaml
```

## Good Input Image Tips

For better results:

1. Use one character only
2. Use a white or plain background
3. Keep the full body visible
4. Make arms and legs separate from the body
5. PNG works best

## Common Errors

### 1. `IndexError: list index out of range`

Reason:

You ran:

```powershell
python image_to_animation.py
```

Fix:

Use input image and output folder:

```powershell
python image_to_animation.py drawings/garlic.png garlic_out
```

### 2. `Failed to get bounding box`

Reason:

TorchServe is not running.

Fix:

Start TorchServe first, then test:

```powershell
curl http://localhost:8080/ping
```

### 3. `Token Authorization failed`

Reason:

TorchServe was started with token auth enabled.

Fix:

Restart with:

```powershell
..\venv\Scripts\torchserve.exe --start --ts-config config.local.properties --foreground --disable-token-auth
```

### 4. `.model_server.pid` lock error

Reason:

TorchServe stopped badly and left a stale pid file.

Fix:

```powershell
Remove-Item "$env:LOCALAPPDATA\Temp\.model_server.pid" -Force
```

Then start TorchServe again.

### 5. Browser UI opens but animation does not work

Check these:

1. TorchServe window is still open
2. `curl http://localhost:8080/ping` returns Healthy
3. Model files exist in `torchserve/model-store`

## Stop TorchServe

Open PowerShell:

```powershell
cd "D:\my ai\skethc anything\AnimatedDrawings\torchserve"
..\venv\Scripts\torchserve.exe --stop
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

## Important Note

The browser UI and `image_to_animation.py` both depend on TorchServe.

If TorchServe is not running, your own image will not animate.
