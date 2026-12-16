export const MAX_MB = 8;
const ALLOWED = ["image/jpeg", "image/png", "image/webp"];
const MAX_SIDE = 1600;   // never send anything larger than this
const MIN_WIDTH = 800;   // small crops are scaled up so letters have enough pixels
const MAX_UPSCALE = 4;

export function validateImage(file) {
  if (!ALLOWED.includes(file.type)) return "Please choose a JPG, PNG or WebP image";
  if (file.size > MAX_MB * 1024 * 1024) return `Image must be under ${MAX_MB} MB`;
  return null;
}

export function canvasToFile(canvas, name = "capture.jpg") {
  return new Promise((resolve, reject) => {
    canvas.toBlob(
      (blob) =>
        blob
          ? resolve(new File([blob], name, { type: "image/jpeg" }))
          : reject(new Error("Could not prepare the photo")),
      "image/jpeg",
      0.92
    );
  });
}

export function cropAndResize(img, region) {
  const w = img.naturalWidth;
  const h = img.naturalHeight;

  const sx = region ? Math.round((region.x / 100) * w) : 0;
  const sy = region ? Math.round((region.y / 100) * h) : 0;
  const sw = region ? Math.round((region.width / 100) * w) : w;
  const sh = region ? Math.round((region.height / 100) * h) : h;

  if (sw < 10 || sh < 10) throw new Error("The selected area is too small");

  const longest = Math.max(sw, sh);
  let scale = 1;
  if (longest > MAX_SIDE) {
    scale = MAX_SIDE / longest;
  } else if (sw < MIN_WIDTH) {
    scale = Math.min(MIN_WIDTH / sw, MAX_UPSCALE, MAX_SIDE / longest);
  }

  const canvas = document.createElement("canvas");
  canvas.width = Math.round(sw * scale);
  canvas.height = Math.round(sh * scale);

  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#fff"; // PNGs with transparency would turn black as JPEG
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.imageSmoothingEnabled = true;
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(img, sx, sy, sw, sh, 0, 0, canvas.width, canvas.height);

  return canvasToFile(canvas, "plate.jpg");
}