const art = document.getElementById("current-art");
const image = art.querySelector("img");
const motion = matchMedia("(prefers-reduced-motion: no-preference)");
let effect;
let canvas;
let introduction;
let introduced = false;
let pageActive = true;

function showStill() {
  introduction?.disconnect();
  effect?.destroy();
  canvas?.remove();
  introduction = effect = canvas = undefined;
}

function paintCrest(context, width, height) {
  const scale = Math.max(width / image.naturalWidth, height / image.naturalHeight);
  const renderedWidth = image.naturalWidth * scale;
  const renderedHeight = image.naturalHeight * scale;
  context.drawImage(image, width - renderedWidth, (height - renderedHeight) / 2,
    renderedWidth, renderedHeight);
}

async function showCurrent() {
  if (!pageActive || !motion.matches || effect) return;
  try {
    const { createRipple } = await import("./ripple.mjs");
    await image.decode();
    if (!pageActive || !motion.matches || effect) return;
    canvas = document.createElement("canvas");
    canvas.className = "current-ripple";
    art.append(canvas);

    // Refract a copy of the artwork while the original image stays available.
    effect = createRipple({
      source: document.createElement("canvas"),
      content: art,
      output: canvas,
      paintSource: paintCrest,
    }, {
      amplitude: .8,
      shine: .045,
      dispersion: 0,
      refraction: 52,
      speed: .9,
      wavelength: 116,
      rings: 1.25,
      decay: 1.9,
      trigger: "click",
      interval: 0,
    });
    if (!effect) {
      showStill();
      return;
    }
    canvas.addEventListener("webglcontextlost", showStill, { once: true });

    if (!introduced) {
      introduction = new IntersectionObserver(([entry]) => {
        if (!entry.isIntersecting) return;
        introduction.disconnect();
        introduced = true;
        const { clientWidth: width, clientHeight: height } = art;
        effect.splash(width * .61, height * .33, .95);
      }, { threshold: .22 });
      introduction.observe(art);
    }
  } catch {
    showStill();
  }
}

motion.addEventListener("change", () => {
  if (motion.matches) showCurrent();
  else showStill();
});
addEventListener("pagehide", () => {
  pageActive = false;
  showStill();
});
addEventListener("pageshow", () => {
  pageActive = true;
  showCurrent();
});
showCurrent();
