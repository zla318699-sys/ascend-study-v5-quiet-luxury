// Runs before the first paint so that the chosen look never flashes. Holds appearance and language, nothing else.
(function () {
  var root = document.documentElement;
  var look;
  try {
    look = JSON.parse(localStorage.getItem("ascend.look") || "{}") || {};
  } catch {
    look = {};
  }
  var palettes = ["heritage", "serenity", "cocoa", "golden", "espresso", "ocean"];
  var dark = look.theme === "dark" || (look.theme !== "light" && matchMedia("(prefers-color-scheme: dark)").matches);
  root.dataset.palette = palettes.indexOf(look.palette) < 0 ? "heritage" : look.palette;
  root.dataset.mode = dark ? "dark" : "light";
  if (look.motion === "reduced" || look.motion === "full") root.dataset.motion = look.motion;
  if (look.locale === "en") {
    root.lang = "en";
    root.dir = "ltr";
  }
})();
