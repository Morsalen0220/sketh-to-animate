const motions = window.STUDIO_MOTIONS || {};

const stepNumber = document.getElementById("stepNumber");
const stepTitle = document.getElementById("stepTitle");
const stepLead = document.getElementById("stepLead");
const stepChip = document.getElementById("stepChip");
const checklistTitle = document.getElementById("checklistTitle");
const checklistItems = document.getElementById("checklistItems");
const exampleBlock = document.getElementById("exampleBlock");
const statusBox = document.getElementById("statusBox");
const workspaceTitle = document.getElementById("workspaceTitle");
const workspacePill = document.getElementById("workspacePill");
const progressBars = Array.from(document.querySelectorAll(".progress-bar span"));

const drawingInput = document.getElementById("drawingInput");
const fileName = document.getElementById("fileName");
const healthButton = document.getElementById("healthButton");
const prevButton = document.getElementById("prevButton");
const nextButton = document.getElementById("nextButton");
const nextLabel = document.getElementById("nextLabel");
const downloadLink = document.getElementById("downloadLink");

const step1Panel = document.getElementById("step1Panel");
const step3Panel = document.getElementById("step3Panel");
const step4Panel = document.getElementById("step4Panel");
const step5Panel = document.getElementById("step5Panel");

const maskAddButton = document.getElementById("maskAddButton");
const maskEraseButton = document.getElementById("maskEraseButton");
const resetMaskButton = document.getElementById("resetMaskButton");
const sizeButtons = Array.from(document.querySelectorAll(".size-button"));
const tabButtons = Array.from(document.querySelectorAll(".tab-button"));

const editorCanvas = document.getElementById("editorCanvas");
const gifPreview = document.getElementById("gifPreview");
const emptyState = document.getElementById("emptyState");
const assetRow = document.getElementById("assetRow");
const motionInputs = Array.from(document.querySelectorAll('input[name="motionOption"]'));

const ctx = editorCanvas.getContext("2d");

const stepConfig = {
  1: {
    chip: "Ready",
    title: "Upload a Drawing",
    lead: "Upload one clear character, then step through box, mask, and joint cleanup.",
    checklistTitle: "Checklist",
    items: [
      "One character only",
      "Plain or white background",
      "Arms and legs visible",
    ],
    examples: [
      "Step 1 uploads the image and automatically detects the first character.",
    ],
    workspaceTitle: "Upload",
    workspacePill: "Step 1",
    nextLabel: "Detect Character",
  },
  2: {
    chip: "Adjust Box",
    title: "Find the Character",
    lead: "Resize or move the box so it tightly fits one character before continuing.",
    checklistTitle: "Checklist",
    items: [
      "Keep the full body inside the box",
      "Leave a little breathing room around hands and feet",
      "Drag a corner handle or drag inside the box to move it",
    ],
    examples: [
      "This step controls the crop used for mask and joint generation.",
    ],
    workspaceTitle: "Bounding Box",
    workspacePill: "Step 2",
    nextLabel: "Use This Crop",
  },
  3: {
    chip: "Mask Edit",
    title: "Highlight the Character",
    lead: "Paint the mask to add missing body parts or erase extra background.",
    checklistTitle: "Checklist",
    items: [
      "Use Add Mask to paint missing areas",
      "Use Remove Mask to cut away the background",
      "Reset Mask restores the auto-generated mask",
    ],
    examples: [
      "This mask decides which pixels belong to the character during animation.",
    ],
    workspaceTitle: "Mask Editor",
    workspacePill: "Step 3",
    nextLabel: "Save Mask",
  },
  4: {
    chip: "Joint Edit",
    title: "Mark the Character's Joints",
    lead: "Drag each point until the skeleton sits naturally on the character.",
    checklistTitle: "Checklist",
    items: [
      "Shoulders, elbows, hips, knees, hands, and feet should sit on the body",
      "Keep the torso line centered",
      "If a limb is missing, move its joints away from the body",
    ],
    examples: [
      "These joints drive the retargeted animation.",
    ],
    workspaceTitle: "Joint Editor",
    workspacePill: "Step 4",
    nextLabel: "Save Joints",
  },
  5: {
    chip: "Render",
    title: "Add Animation",
    lead: "Pick a motion by category and render the final GIF. You can return to edit steps whenever needed.",
    checklistTitle: "Available Motions",
    items: Object.values(motions).map((motion) => `${motion.name} - ${motion.group}`),
    examples: [
      "After rendering, you can download the GIF or go back to adjust mask and joints.",
      "Walking motions here are built from walk-like zombie clip segments because the repo does not include a separate walking BVH.",
    ],
    workspaceTitle: "Animation Preview",
    workspacePill: "Step 5",
    nextLabel: "Render Animation",
  },
};

const state = {
  step: 1,
  sessionId: null,
  busy: false,
  image: null,
  textureImage: null,
  maskOriginalImage: null,
  gifUrl: "",
  imageSize: { width: 0, height: 0 },
  bbox: null,
  skeleton: [],
  selectedMotion: motionInputs.find((input) => input.checked)?.value || "dab",
  activeMotionGroup: "All",
  display: { width: 0, height: 0, offsetX: 0, offsetY: 0, scale: 1 },
  bboxMode: { dragging: false, handle: null, startX: 0, startY: 0, origin: null },
  maskTool: "add",
  brushSize: 16,
  drawingMask: false,
  draggingJoint: null,
  maskCanvas: document.createElement("canvas"),
};

function setStatus(title, detail) {
  statusBox.innerHTML = `<strong>${title}</strong><span>${detail}</span>`;
}

function setBusy(isBusy) {
  state.busy = isBusy;
  nextButton.disabled = isBusy;
  nextButton.classList.toggle("is-busy", isBusy);
}

function applyMotionFilter(group) {
  state.activeMotionGroup = group;
  tabButtons.forEach((button) => {
    button.classList.toggle("is-active", button.dataset.group === group);
  });

  let firstVisibleInput = null;
  motionInputs.forEach((input) => {
    const option = input.closest(".motion-option");
    const visible = group === "All" || option.dataset.group === group;
    option.classList.toggle("is-filtered-out", !visible);
    if (visible && !firstVisibleInput) {
      firstVisibleInput = input;
    }
  });

  const selectedInput = motionInputs.find((input) => input.checked);
  const selectedVisible = selectedInput && !selectedInput.closest(".motion-option").classList.contains("is-filtered-out");
  if (!selectedVisible && firstVisibleInput) {
    firstVisibleInput.checked = true;
    state.selectedMotion = firstVisibleInput.value;
  }
}

function applyStep(step) {
  state.step = step;
  const config = stepConfig[step];
  stepNumber.textContent = String(step);
  stepChip.textContent = config.chip;
  stepTitle.textContent = config.title;
  stepLead.textContent = config.lead;
  checklistTitle.textContent = config.checklistTitle;
  workspaceTitle.textContent = config.workspaceTitle;
  workspacePill.textContent = config.workspacePill;
  nextLabel.textContent = config.nextLabel;

  checklistItems.innerHTML = config.items
    .map((item) => `<p><span></span>${item}</p>`)
    .join("");

  exampleBlock.innerHTML = config.examples
    .map((text) => `<div class="example-tile">${text}</div>`)
    .join("");

  progressBars.forEach((bar, index) => {
    bar.classList.toggle("is-active", index < step);
  });

  prevButton.disabled = step === 1 || state.busy;
  step1Panel.classList.toggle("is-hidden", step !== 1);
  step3Panel.classList.toggle("is-hidden", step !== 3);
  step4Panel.classList.toggle("is-hidden", step !== 4);
  step5Panel.classList.toggle("is-hidden", step !== 5);
  downloadLink.classList.toggle("disabled", !state.gifUrl);
  if (step === 5) {
    applyMotionFilter(state.activeMotionGroup);
  }

  redrawWorkspace();
}

function drawEmpty() {
  editorCanvas.classList.remove("is-visible");
  gifPreview.classList.remove("is-visible");
  emptyState.classList.remove("is-hidden");
}

function showCanvas() {
  emptyState.classList.add("is-hidden");
  gifPreview.classList.remove("is-visible");
  editorCanvas.classList.add("is-visible");
}

function showGif() {
  emptyState.classList.add("is-hidden");
  editorCanvas.classList.remove("is-visible");
  gifPreview.classList.add("is-visible");
}

function getCanvasLayout(width, height) {
  const frame = document.getElementById("canvasFrame");
  const maxWidth = Math.max(frame.clientWidth - 32, 100);
  const maxHeight = Math.max(frame.clientHeight - 32, 100);
  const scale = Math.min(maxWidth / width, maxHeight / height, 1);
  const displayWidth = Math.round(width * scale);
  const displayHeight = Math.round(height * scale);
  return {
    width: displayWidth,
    height: displayHeight,
    offsetX: Math.round((frame.clientWidth - displayWidth) / 2),
    offsetY: Math.round((frame.clientHeight - displayHeight) / 2),
    scale,
  };
}

function drawBoundingBoxStep() {
  if (!state.image || !state.bbox) {
    drawEmpty();
    return;
  }

  const layout = getCanvasLayout(state.image.width, state.image.height);
  state.display = layout;
  editorCanvas.width = document.getElementById("canvasFrame").clientWidth;
  editorCanvas.height = document.getElementById("canvasFrame").clientHeight;
  ctx.clearRect(0, 0, editorCanvas.width, editorCanvas.height);
  ctx.fillStyle = "#6f6f6f";
  ctx.fillRect(0, 0, editorCanvas.width, editorCanvas.height);
  ctx.drawImage(state.image, layout.offsetX, layout.offsetY, layout.width, layout.height);

  const box = toDisplayBBox(state.bbox);
  ctx.strokeStyle = "#56b3f4";
  ctx.lineWidth = 3;
  ctx.strokeRect(box.left, box.top, box.width, box.height);
  drawHandle(box.left, box.top);
  drawHandle(box.left + box.width, box.top);
  drawHandle(box.left, box.top + box.height);
  drawHandle(box.left + box.width, box.top + box.height);
  showCanvas();
}

function drawHandle(x, y) {
  ctx.fillStyle = "#56b3f4";
  ctx.beginPath();
  ctx.arc(x, y, 6, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = "#ffffff";
  ctx.lineWidth = 2;
  ctx.stroke();
}

function ensureMaskCanvas() {
  if (!state.maskOriginalImage) {
    return false;
  }
  state.maskCanvas.width = state.maskOriginalImage.width;
  state.maskCanvas.height = state.maskOriginalImage.height;
  const maskCtx = state.maskCanvas.getContext("2d");
  maskCtx.clearRect(0, 0, state.maskCanvas.width, state.maskCanvas.height);
  maskCtx.drawImage(state.maskOriginalImage, 0, 0);
  return true;
}

function drawMaskStep() {
  if (!state.textureImage || !state.maskCanvas.width) {
    drawEmpty();
    return;
  }

  const layout = getCanvasLayout(state.textureImage.width, state.textureImage.height);
  state.display = layout;
  editorCanvas.width = document.getElementById("canvasFrame").clientWidth;
  editorCanvas.height = document.getElementById("canvasFrame").clientHeight;
  ctx.clearRect(0, 0, editorCanvas.width, editorCanvas.height);
  ctx.fillStyle = "#848484";
  ctx.fillRect(0, 0, editorCanvas.width, editorCanvas.height);

  const maskCtx = state.maskCanvas.getContext("2d");
  const maskData = maskCtx.getImageData(0, 0, state.maskCanvas.width, state.maskCanvas.height).data;

  const composite = document.createElement("canvas");
  composite.width = state.textureImage.width;
  composite.height = state.textureImage.height;
  const compositeCtx = composite.getContext("2d");
  compositeCtx.drawImage(state.textureImage, 0, 0);
  const frame = compositeCtx.getImageData(0, 0, composite.width, composite.height);
  for (let index = 0; index < maskData.length; index += 4) {
    const alpha = maskData[index];
    frame.data[index + 3] = alpha > 127 ? 255 : 55;
  }
  compositeCtx.putImageData(frame, 0, 0);

  ctx.drawImage(composite, layout.offsetX, layout.offsetY, layout.width, layout.height);
  showCanvas();
}

function drawJointStep() {
  if (!state.textureImage || !state.skeleton.length) {
    drawEmpty();
    return;
  }

  const layout = getCanvasLayout(state.textureImage.width, state.textureImage.height);
  state.display = layout;
  editorCanvas.width = document.getElementById("canvasFrame").clientWidth;
  editorCanvas.height = document.getElementById("canvasFrame").clientHeight;
  ctx.clearRect(0, 0, editorCanvas.width, editorCanvas.height);
  ctx.fillStyle = "#b4b4b4";
  ctx.fillRect(0, 0, editorCanvas.width, editorCanvas.height);
  ctx.drawImage(state.textureImage, layout.offsetX, layout.offsetY, layout.width, layout.height);

  const byName = Object.fromEntries(state.skeleton.map((joint) => [joint.name, joint]));
  ctx.strokeStyle = "#17395f";
  ctx.lineWidth = 3;
  state.skeleton.forEach((joint) => {
    if (!joint.parent) {
      return;
    }
    const parent = byName[joint.parent];
    if (!parent) {
      return;
    }
    const p1 = imageToCanvas(parent.loc[0], parent.loc[1]);
    const p2 = imageToCanvas(joint.loc[0], joint.loc[1]);
    ctx.beginPath();
    ctx.moveTo(p1.x, p1.y);
    ctx.lineTo(p2.x, p2.y);
    ctx.stroke();
  });

  state.skeleton.forEach((joint) => {
    const point = imageToCanvas(joint.loc[0], joint.loc[1]);
    ctx.fillStyle = "#ffffff";
    ctx.beginPath();
    ctx.arc(point.x, point.y, 7, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#17395f";
    ctx.beginPath();
    ctx.arc(point.x, point.y, 5, 0, Math.PI * 2);
    ctx.fill();
  });
  showCanvas();
}

function redrawWorkspace() {
  if (state.step === 2) {
    drawBoundingBoxStep();
  } else if (state.step === 3) {
    drawMaskStep();
  } else if (state.step === 4) {
    drawJointStep();
  } else if (state.step === 5 && state.gifUrl) {
    showGif();
  } else if (state.step > 1 && state.textureImage) {
    drawJointStep();
  } else {
    drawEmpty();
  }
}

function imageToCanvas(x, y) {
  return {
    x: state.display.offsetX + x * state.display.scale,
    y: state.display.offsetY + y * state.display.scale,
  };
}

function canvasToImage(x, y) {
  return {
    x: Math.round((x - state.display.offsetX) / state.display.scale),
    y: Math.round((y - state.display.offsetY) / state.display.scale),
  };
}

function toDisplayBBox(bbox) {
  return {
    left: state.display.offsetX + bbox.left * state.display.scale,
    top: state.display.offsetY + bbox.top * state.display.scale,
    width: (bbox.right - bbox.left) * state.display.scale,
    height: (bbox.bottom - bbox.top) * state.display.scale,
  };
}

function clientPosition(event) {
  const rect = editorCanvas.getBoundingClientRect();
  return {
    x: event.clientX - rect.left,
    y: event.clientY - rect.top,
  };
}

function pickBBoxHandle(point) {
  const box = toDisplayBBox(state.bbox);
  const handles = {
    tl: { x: box.left, y: box.top },
    tr: { x: box.left + box.width, y: box.top },
    bl: { x: box.left, y: box.top + box.height },
    br: { x: box.left + box.width, y: box.top + box.height },
  };
  for (const [key, handle] of Object.entries(handles)) {
    if (Math.hypot(point.x - handle.x, point.y - handle.y) < 12) {
      return key;
    }
  }
  if (
    point.x >= box.left &&
    point.x <= box.left + box.width &&
    point.y >= box.top &&
    point.y <= box.top + box.height
  ) {
    return "move";
  }
  return null;
}

function clampBBox(bbox) {
  const width = state.imageSize.width;
  const height = state.imageSize.height;
  bbox.left = Math.max(0, Math.min(bbox.left, width - 2));
  bbox.top = Math.max(0, Math.min(bbox.top, height - 2));
  bbox.right = Math.max(bbox.left + 2, Math.min(bbox.right, width));
  bbox.bottom = Math.max(bbox.top + 2, Math.min(bbox.bottom, height));
}

function updateBBoxFromDrag(point) {
  const current = canvasToImage(point.x, point.y);
  const origin = state.bboxMode.origin;
  const bbox = { ...state.bbox };

  if (state.bboxMode.handle === "move") {
    const dx = current.x - state.bboxMode.startX;
    const dy = current.y - state.bboxMode.startY;
    bbox.left = origin.left + dx;
    bbox.right = origin.right + dx;
    bbox.top = origin.top + dy;
    bbox.bottom = origin.bottom + dy;
  } else if (state.bboxMode.handle === "tl") {
    bbox.left = current.x;
    bbox.top = current.y;
  } else if (state.bboxMode.handle === "tr") {
    bbox.right = current.x;
    bbox.top = current.y;
  } else if (state.bboxMode.handle === "bl") {
    bbox.left = current.x;
    bbox.bottom = current.y;
  } else if (state.bboxMode.handle === "br") {
    bbox.right = current.x;
    bbox.bottom = current.y;
  }

  clampBBox(bbox);
  state.bbox = bbox;
  drawBoundingBoxStep();
}

function paintMaskAt(point) {
  if (!state.maskCanvas.width) {
    return;
  }
  const maskCtx = state.maskCanvas.getContext("2d");
  const imagePoint = canvasToImage(point.x, point.y);
  maskCtx.globalCompositeOperation = "source-over";
  maskCtx.fillStyle = state.maskTool === "add" ? "#ffffff" : "#000000";
  maskCtx.beginPath();
  maskCtx.arc(imagePoint.x, imagePoint.y, state.brushSize, 0, Math.PI * 2);
  maskCtx.fill();
  drawMaskStep();
}

function pickJoint(point) {
  let winner = null;
  let bestDistance = 18;
  state.skeleton.forEach((joint, index) => {
    const canvasPoint = imageToCanvas(joint.loc[0], joint.loc[1]);
    const distance = Math.hypot(point.x - canvasPoint.x, point.y - canvasPoint.y);
    if (distance < bestDistance) {
      winner = index;
      bestDistance = distance;
    }
  });
  return winner;
}

function renderAssets(files) {
  const assets = [
    ["texture.png", "Character"],
    ["mask.png", "Mask"],
    ["joint_overlay.png", "Joints"],
  ].filter(([name]) => files[name]);
  assetRow.innerHTML = assets
    .map(
      ([name, label]) => `
        <div class="asset-card">
          <img src="${files[name]}?v=${Date.now()}" alt="${label}">
          <strong>${label}</strong>
        </div>
      `
    )
    .join("");
}

async function readApiPayload(response) {
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    return response.json();
  }

  const text = await response.text();
  const cleaned = text.trim();
  if (!cleaned) {
    return {};
  }

  return {
    error: cleaned.startsWith("<")
      ? "Server returned an HTML error page instead of JSON."
      : cleaned,
  };
}

async function apiRequest(url, options) {
  const response = await fetch(url, options);
  const payload = await readApiPayload(response);
  if (!response.ok) {
    throw new Error(payload.error || payload.message || `Request failed with HTTP ${response.status}.`);
  }
  return payload;
}

async function fetchSession(sessionId) {
  const payload = await apiRequest(`/api/studio/session/${sessionId}`);
  applyPayload(payload);
  return payload;
}

function loadImage(url) {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = reject;
    image.src = `${url}?v=${Date.now()}`;
  });
}

async function applyPayload(payload) {
  state.sessionId = payload.id;
  state.imageSize = payload.image_size || state.imageSize;
  if (payload.bbox) {
    state.bbox = payload.bbox;
  }
  if (payload.char_cfg?.skeleton) {
    state.skeleton = payload.char_cfg.skeleton;
  }
  if (payload.files["image.png"]) {
    state.image = await loadImage(payload.files["image.png"]);
  }
  if (payload.files["texture.png"]) {
    state.textureImage = await loadImage(payload.files["texture.png"]);
  }
  if (payload.files["mask.png"]) {
    state.maskOriginalImage = await loadImage(payload.files["mask.png"]);
    ensureMaskCanvas();
  }
  if (payload.files["video.gif"]) {
    state.gifUrl = payload.files["video.gif"];
    gifPreview.src = `${payload.files["video.gif"]}?v=${Date.now()}`;
    downloadLink.href = payload.files["video.gif"];
    downloadLink.classList.remove("disabled");
  }
  renderAssets(payload.files);
  setStatus(
    payload.status === "complete" ? "Done" : "Working",
    payload.message || "Ready."
  );
  redrawWorkspace();
}

async function createSessionFromUpload() {
  const file = drawingInput.files[0];
  if (!file) {
    throw new Error("Choose an image first.");
  }
  const formData = new FormData();
  formData.append("drawing", file);
  const payload = await apiRequest("/api/studio/session", { method: "POST", body: formData });
  await applyPayload(payload);
  return payload;
}

async function saveBBoxAndGenerate() {
  const payload = await apiRequest(`/api/studio/session/${state.sessionId}/bbox`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(state.bbox),
  });
  await applyPayload(payload);
}

async function saveMask() {
  const dataUrl = state.maskCanvas.toDataURL("image/png");
  const payload = await apiRequest(`/api/studio/session/${state.sessionId}/mask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ mask: dataUrl }),
  });
  await applyPayload(payload);
}

async function saveJoints() {
  const payload = await apiRequest(`/api/studio/session/${state.sessionId}/joints`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ skeleton: state.skeleton }),
  });
  await applyPayload(payload);
}

async function renderAnimation() {
  await apiRequest(`/api/studio/session/${state.sessionId}/render`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ motion: state.selectedMotion }),
  });
  setStatus("Rendering", "Animation render started.");
  await pollRender();
}

async function pollRender() {
  while (true) {
    const payload = await fetchSession(state.sessionId);
    if (payload.status === "complete") {
      showGif();
      setStatus("Animation Ready", `${motions[state.selectedMotion].name} GIF is ready.`);
      return;
    }
    if (payload.status === "error") {
      throw new Error(payload.message || "Render failed.");
    }
    await new Promise((resolve) => setTimeout(resolve, 1500));
  }
}

function resetStudio() {
  state.step = 1;
  state.sessionId = null;
  state.image = null;
  state.textureImage = null;
  state.maskOriginalImage = null;
  state.gifUrl = "";
  state.imageSize = { width: 0, height: 0 };
  state.bbox = null;
  state.skeleton = [];
  state.maskCanvas.width = 0;
  state.maskCanvas.height = 0;
  gifPreview.removeAttribute("src");
  downloadLink.href = "#";
  downloadLink.classList.add("disabled");
  assetRow.innerHTML = "";
  fileName.textContent = "PNG, JPG, JPEG, or WEBP";
  drawingInput.value = "";
  setStatus("Ready", "Upload a drawing to begin the guided flow.");
  applyStep(1);
  drawEmpty();
}

async function handleNext() {
  if (state.busy) {
    return;
  }

  setBusy(true);
  try {
    if (state.step === 1) {
      await createSessionFromUpload();
      setStatus("Character Found", "Adjust the box and continue.");
      applyStep(2);
    } else if (state.step === 2) {
      await saveBBoxAndGenerate();
      setStatus("Mask Ready", "Add or remove mask where needed.");
      applyStep(3);
    } else if (state.step === 3) {
      await saveMask();
      setStatus("Mask Saved", "Drag the joint points into place.");
      applyStep(4);
    } else if (state.step === 4) {
      await saveJoints();
      setStatus("Joints Saved", "Choose a motion and render the animation.");
      applyStep(5);
    } else if (state.step === 5) {
      await renderAnimation();
    }
  } catch (error) {
    setStatus("Error", error.message);
  } finally {
    setBusy(false);
  }
}

function handlePrev() {
  if (state.busy || state.step === 1) {
    return;
  }
  if (state.step === 5 && state.gifUrl) {
    gifPreview.classList.remove("is-visible");
  }
  applyStep(state.step - 1);
}

motionInputs.forEach((input) => {
  input.addEventListener("change", () => {
    if (input.checked) {
      state.selectedMotion = input.value;
    }
  });
});

tabButtons.forEach((button) => {
  button.addEventListener("click", () => {
    applyMotionFilter(button.dataset.group);
  });
});

drawingInput.addEventListener("change", () => {
  if (drawingInput.files[0]) {
    fileName.textContent = drawingInput.files[0].name;
    setStatus("Image Ready", "Click Detect Character to continue.");
  }
});

healthButton.addEventListener("click", async () => {
  setStatus("Checking", "Looking for TorchServe.");
  try {
    const payload = await apiRequest("/api/health");
    setStatus(payload.ok ? "Server Ready" : "Server Missing", payload.message);
  } catch (error) {
    setStatus("Server Missing", error.message);
  }
});

prevButton.addEventListener("click", handlePrev);
nextButton.addEventListener("click", handleNext);

maskAddButton.addEventListener("click", () => {
  state.maskTool = "add";
  maskAddButton.classList.add("is-active");
  maskEraseButton.classList.remove("is-active");
});

maskEraseButton.addEventListener("click", () => {
  state.maskTool = "erase";
  maskEraseButton.classList.add("is-active");
  maskAddButton.classList.remove("is-active");
});

sizeButtons.forEach((button) => {
  button.addEventListener("click", () => {
    state.brushSize = Number(button.dataset.size);
    sizeButtons.forEach((item) => item.classList.remove("is-active"));
    button.classList.add("is-active");
  });
});

resetMaskButton.addEventListener("click", () => {
  ensureMaskCanvas();
  drawMaskStep();
});

editorCanvas.addEventListener("pointerdown", (event) => {
  const point = clientPosition(event);
  if (state.step === 2 && state.bbox) {
    const handle = pickBBoxHandle(point);
    if (!handle) {
      return;
    }
    const imagePoint = canvasToImage(point.x, point.y);
    state.bboxMode = {
      dragging: true,
      handle,
      startX: imagePoint.x,
      startY: imagePoint.y,
      origin: { ...state.bbox },
    };
  } else if (state.step === 3) {
    state.drawingMask = true;
    paintMaskAt(point);
  } else if (state.step === 4) {
    state.draggingJoint = pickJoint(point);
  }
});

editorCanvas.addEventListener("pointermove", (event) => {
  const point = clientPosition(event);
  if (state.step === 2 && state.bboxMode.dragging) {
    updateBBoxFromDrag(point);
  } else if (state.step === 3 && state.drawingMask) {
    paintMaskAt(point);
  } else if (state.step === 4 && state.draggingJoint !== null) {
    const imagePoint = canvasToImage(point.x, point.y);
    state.skeleton[state.draggingJoint].loc = [
      Math.max(0, Math.min(imagePoint.x, state.textureImage.width)),
      Math.max(0, Math.min(imagePoint.y, state.textureImage.height)),
    ];
    drawJointStep();
  }
});

editorCanvas.addEventListener("pointerup", () => {
  state.bboxMode.dragging = false;
  state.drawingMask = false;
  state.draggingJoint = null;
});

editorCanvas.addEventListener("pointerleave", () => {
  state.bboxMode.dragging = false;
  state.drawingMask = false;
  state.draggingJoint = null;
});

window.addEventListener("resize", redrawWorkspace);
downloadLink.addEventListener("click", () => {
  if (!state.gifUrl) {
    return;
  }
});

applyStep(1);
drawEmpty();
