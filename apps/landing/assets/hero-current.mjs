const art = document.getElementById("current-art");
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

async function showCurrent() {
  if (!pageActive || !motion.matches || effect) return;
  try {
    const { createRipple } = await import("./ripple.mjs");
    if (!pageActive || !motion.matches || effect) return;
    canvas = document.createElement("canvas");
    canvas.className = "current-ripple";
    art.append(canvas);

    // Use the overlay API. Leave all artwork and content in the normal DOM.
    effect = createRipple({
      source: document.createElement("canvas"),
      content: art,
      output: canvas,
    }, {
      amplitude: 1.35,
      shine: .95,
      speed: .82,
      wavelength: 44,
      rings: 3,
      decay: 1.45,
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
        effect.splash(width * .72, height * .19, 1);
        effect.splash(width * .44, height * .36, .48);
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
