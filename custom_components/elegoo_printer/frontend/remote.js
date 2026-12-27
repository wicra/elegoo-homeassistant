/**
 * The remote control of a Centauri Carbon 2: a page of Home Assistant that
 * stands in for the printer's screen.
 *
 * Plain JavaScript, no build step. Names and states come from Home Assistant,
 * already translated; only the words in TEXTS are this page's own.
 */

const TEXTS = {
  en: {
    noPrinter: "No Centauri Carbon 2 is connected right now.",
    offline: "The printer does not answer. It may be switched off.",
    camera: "Camera",
    noPicture: "No picture from the camera",
    inside: "3D",
    live: "Live",
    play: "Watch it being built",
    whole: "Back to the current print",
    latest: "Back to the last print",
    show: "See in 3D",
    layerOf: (layer, layers) => `Layer ${layer} of ${layers}`,
    turnIt: "Print in 3D. The arrow keys turn it, + and - zoom.",
    noLines: "Nothing to show in 3D yet",
    readingLines: "Reading the file on the printer…",
    drawing: "Drawing…",
    linesLater: "The printer does not hand over its files while it prints. This one can be seen in 3D once it is at rest.",
    noWebgl: "This browser cannot draw in 3D.",
    leftOver: "Remaining weight",
    leftOnSpool: (grams) => `${grams} g left`,
    weigh: "Weight left?",
    weighAsk: (tray) => `How many grams of filament are left on the spool of ${tray}? A new spool usually holds 1000 g. Each print is then taken off.`,
    weighAskOne: "How many grams of filament are left on the spool? A new spool usually holds 1000 g. Each print is then taken off.",
    save: "Save",
    short: (tray, needed, left) => `${tray} will run out: ${needed} g needed, ${left} g left.`,
    needs: (grams) => `${grams} g`,
    print: "Print",
    nothing: "Nothing is being printed",
    layer: "Layer",
    left: "left",
    pause: "Pause",
    resume: "Resume",
    stop: "Stop",
    stopAsk: "Stop the print? It cannot be resumed.",
    emergency: "Emergency stop",
    emergencyAsk:
      "Cut everything at once? The print is lost and the printer has to be restarted.",
    filament: "Filament",
    load: "Load",
    loaded: "At the head",
    empty: "Empty",
    unload: "Take out",
    refill: "Next tray of the same filament when one runs out",
    test: "Test the Canvas",
    testAsk:
      "Load each tray in turn? It takes a few minutes and purges a little filament.",
    notTaken: "Reaches the head, but is not taken in",
    secondTry: "Works at the second try",
    checking: "The trays are tried first, then it starts:",
    notStarted: "Not started: a tray it needs does not feed",
    notStartedNow: "Look at the filament of that tray, load it again, then start the print again.",
    justNow: "It happened just now.",
    ago: (time) => `It happened ${time} ago.`,
    gone: "It is over now.",
    understood: "OK",
    testing: "Testing",
    waiting: "Waiting",
    notTested: "Not tested",
    noAnswer: "No answer",
    ok: "Works",
    heat: "Temperatures",
    nozzle: "Nozzle",
    bed: "Bed",
    chamber: "Chamber",
    off: "Off",
    set: "Set",
    target: "Target",
    fans: "Fans and speed",
    modelFan: "Model",
    auxFan: "Side",
    boxFan: "Chamber",
    light: "Light",
    speed: "Speed",
    speeds: {},
    move: "Move",
    step: "Step",
    home: "Home",
    up: "Up",
    down: "Down",
    plateAsk: "Is the plate empty? The nozzle comes down to it.",
    checks: "Measurements",
    files: "Files",
    free: "free",
    noFiles: "No file on the printer",
    printIt: "Print",
    printAsk: "Start this print? The plate must be empty.",
    tray: "Filament",
    automatic: "The printer decides",
    level: "Measure the plate first",
    check: "Try the trays first (about 1 min each)",
    film: "Make a time-lapse",
    smooth: "Smooth side of the plate up (B)",
    remove: "Delete",
    removeAsk: "Delete this file from the printer?",
    history: "Last prints",
    noHistory: "No print yet",
    complete: "Finished",
    stopped: "Stopped",
    error: "Failed",
    watch: "Watch the video",
    makeVideo: "Make the video",
    makeAsk:
      "Make a video of this print? The printer can try only once; wait until it had time to do it by itself.",
    videoSoon: "The printer is making the video",
    loadingVideo: "Fetching the video from the printer…",
    yes: "Yes",
    cancel: "Cancel",
    close: "Close",
    sent: "Sent to the printer",
    whatNow: {
      filament_not_fed: "Load the tray again, then resume.",
      filament_not_extruding: "Load the tray again. If it comes back, the nozzle may be clogged.",
      filament_not_unloading: "Try “Take out”, then load the tray again.",
      filament_left_in_toolhead: "Try “Take out”, then load the tray again.",
      filament_not_cut: "Try “Take out”. If it comes back, look at the cutter of the head.",
      canvas_disconnected: "Look at the cable between the Canvas and the printer.",
      filament_runout: "Put a new spool in, load it, then resume.",
      toolhead_cover_open: "Close the cover of the head, then resume.",
      object_on_plate: "Clear the plate, then resume.",
    },
    refusals: [],
  },
  fr: {
    noPrinter: "Aucune Centauri Carbon 2 n'est connectée en ce moment.",
    offline: "L'imprimante ne répond pas. Elle est peut-être éteinte.",
    camera: "Caméra",
    noPicture: "Pas d'image de la caméra",
    inside: "3D",
    live: "En direct",
    play: "La voir se construire",
    whole: "Revenir à l'impression en cours",
    latest: "Revenir à la dernière",
    show: "Voir en 3D",
    layerOf: (layer, layers) => `Couche ${layer} sur ${layers}`,
    turnIt: "Impression en 3D. Les flèches la tournent, + et - l'agrandissent.",
    noLines: "Rien à montrer en 3D pour l'instant",
    readingLines: "Lecture du fichier sur l'imprimante…",
    drawing: "Dessin…",
    linesLater: "L'imprimante ne donne pas ses fichiers pendant qu'elle imprime. Celui-ci se verra en 3D une fois qu'elle sera au repos.",
    noWebgl: "Ce navigateur ne sait pas dessiner en 3D.",
    leftOver: "Poids restant",
    leftOnSpool: (grams) => `reste ${grams} g`,
    weigh: "Poids restant ?",
    weighAsk: (tray) => `Combien de grammes de filament reste-t-il sur la bobine ${tray} ? Une bobine neuve en contient en général 1000. Chaque impression sera ensuite retirée.`,
    weighAskOne: "Combien de grammes de filament reste-t-il sur la bobine ? Une bobine neuve en contient en général 1000. Chaque impression sera ensuite retirée.",
    save: "Enregistrer",
    short: (tray, needed, left) => `${tray} ne suffira pas : il faut ${needed} g, il en reste ${left}.`,
    needs: (grams) => `${grams} g`,
    print: "Impression",
    nothing: "Rien n'est en cours d'impression",
    layer: "Couche",
    left: "restantes",
    pause: "Pause",
    resume: "Reprendre",
    stop: "Arrêter",
    stopAsk: "Arrêter l'impression ? Elle ne pourra pas être reprise.",
    emergency: "Arrêt d'urgence",
    emergencyAsk:
      "Tout couper d'un coup ? L'impression est perdue et il faudra redémarrer l'imprimante.",
    filament: "Filament",
    load: "Charger",
    loaded: "Dans la tête",
    empty: "Vide",
    unload: "Retirer",
    refill: "Passer au bac suivant du même filament quand un bac est fini",
    test: "Tester le Canvas",
    testAsk:
      "Charger chaque bac l'un après l'autre ? Cela prend quelques minutes et purge un peu de filament.",
    notTaken: "Arrive à la tête, mais n'est pas pris",
    secondTry: "Fonctionne au 2ᵉ essai",
    checking: "Les bacs sont essayés d'abord, puis elle démarre :",
    notStarted: "Pas lancée : un bac dont elle a besoin ne se charge pas",
    notStartedNow: "Regarde le filament de ce bac, recharge-le, puis relance l'impression.",
    justNow: "C'est arrivé à l'instant.",
    ago: (time) => `C'est arrivé il y a ${time}.`,
    gone: "C'est passé depuis.",
    understood: "OK",
    testing: "En test",
    waiting: "En attente",
    notTested: "Pas testé",
    noAnswer: "Pas de réponse",
    ok: "Fonctionne",
    heat: "Températures",
    nozzle: "Buse",
    bed: "Plateau",
    chamber: "Caisson",
    off: "Éteindre",
    set: "Régler",
    target: "Cible",
    fans: "Ventilateurs et vitesse",
    modelFan: "Pièce",
    auxFan: "Côté",
    boxFan: "Caisson",
    light: "Lumière",
    speed: "Vitesse",
    speeds: { Silent: "Silence", Balanced: "Normal", Sport: "Sport", Ludicrous: "À fond" },
    move: "Déplacer",
    step: "Pas",
    home: "Origine",
    up: "Monter",
    down: "Descendre",
    plateAsk: "Le plateau est-il vide ? La buse descend jusqu'à lui.",
    checks: "Mesures",
    files: "Fichiers",
    free: "libres",
    noFiles: "Aucun fichier sur l'imprimante",
    printIt: "Imprimer",
    printAsk: "Lancer cette impression ? Le plateau doit être vide.",
    tray: "Filament",
    automatic: "Au choix de l'imprimante",
    level: "Mesurer le plateau avant",
    check: "Essayer les bacs avant (environ 1 min chacun)",
    film: "Faire une vidéo accélérée",
    smooth: "Côté lisse du plateau vers le haut (B)",
    remove: "Supprimer",
    removeAsk: "Supprimer ce fichier de l'imprimante ?",
    history: "Historique",
    noHistory: "Aucune impression pour l'instant",
    complete: "Terminée",
    stopped: "Arrêtée",
    error: "Ratée",
    watch: "Voir la vidéo",
    makeVideo: "Créer la vidéo",
    makeAsk:
      "Créer la vidéo de cette impression ? L'imprimante n'a qu'un seul essai : laisse-lui d'abord le temps de la faire toute seule.",
    videoSoon: "L'imprimante crée la vidéo",
    loadingVideo: "Récupération de la vidéo sur l'imprimante…",
    yes: "Oui",
    cancel: "Annuler",
    close: "Fermer",
    sent: "Envoyé à l'imprimante",
    whatNow: {
      filament_not_fed: "Recharge le bac, puis reprends.",
      filament_not_extruding: "Recharge le bac. Si ça revient, la buse est peut-être bouchée.",
      filament_not_unloading: "Essaie « Retirer », puis recharge le bac.",
      filament_left_in_toolhead: "Essaie « Retirer », puis recharge le bac.",
      filament_not_cut: "Essaie « Retirer ». Si ça revient, regarde le coupe-fil de la tête.",
      canvas_disconnected: "Regarde le câble entre le Canvas et l'imprimante.",
      filament_runout: "Mets une nouvelle bobine, charge-la, puis reprends.",
      toolhead_cover_open: "Referme le capot de la tête, puis reprends.",
      object_on_plate: "Dégage le plateau, puis reprends.",
    },
    refusals: [
      [/Home the axes first/, "Fais d'abord l'origine : l'imprimante ne sait pas où est cet axe."],
      [/would hit it/, "La buse toucherait le plateau."],
      [/must be at rest or paused/, "Il faut que l'imprimante soit au repos ou en pause."],
      [/must be at rest/, "Il faut que l'imprimante soit au repos."],
      [/being tested already/, "Le Canvas est déjà en cours de test."],
      [/no filament in tray A(\d)/, "Il n'y a pas de filament dans ce bac."],
      [/still has/, "L'imprimante a gardé ce fichier."],
      [/is being printed/, "Ce fichier est en cours d'impression."],
      [/is not on the printer/, "Ce fichier n'est plus sur l'imprimante."],
      [/no pictures waiting/, "Il n'y a pas d'images à transformer en vidéo pour cette impression."],
      [/no video/, "L'imprimante n'a pas de vidéo de cette impression."],
      [/not a video/, "L'imprimante n'a pas envoyé une vidéo lisible."],
      [/not reachable|not answer|not available|No acknowledgement/, "L'imprimante ne répond pas."],
      [/refused.*error_code (-?\d+)/, "L'imprimante a refusé."],
    ],
  },
};

const STEPS = [1, 10, 50];
const STYLE = `
  :host { display: block; height: 100%; overflow: auto; background: var(--primary-background-color); color: var(--primary-text-color);
    font-family: var(--ha-font-family-body, Roboto, sans-serif); font-size: 15px; -webkit-tap-highlight-color: transparent; }
  header { position: sticky; top: 0; z-index: 2; display: flex; align-items: center; gap: 4px; box-sizing: border-box;
    padding: env(safe-area-inset-top) 8px 0 4px; min-height: 56px; background: var(--app-header-background-color, var(--primary-color)); color: var(--app-header-text-color, #fff); }
  #title { display: flex; align-items: center; }
  header h1 { flex: 1; min-width: 0; margin: 0 8px; font-size: 20px; font-weight: 400; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  header select { flex: 1; min-width: 0; background: none; color: inherit; border: 0; font-size: 18px; }
  main { display: grid; gap: 12px; padding: 12px; max-width: 1500px; margin: auto; padding-bottom: calc(12px + env(safe-area-inset-bottom)); }
  .column { display: contents; }
  @media (min-width: 760px) { main { grid-template-columns: 1fr 1fr; align-items: start; } .column { display: grid; gap: 12px; align-content: start; } .third { grid-column: 1 / -1; } }
  @media (min-width: 1180px) { main { grid-template-columns: 1.25fr 1fr 1fr; } .third { grid-column: auto; } }
  @media (max-width: 759px) { #alert { order: -3 } #print { order: -2 } #camera { order: -1 } #history { order: 1 } }
  section { background: var(--ha-card-background, var(--card-background-color, #fff)); border-radius: var(--ha-card-border-radius, 12px);
    border: var(--ha-card-border-width, 1px) solid var(--ha-card-border-color, var(--divider-color)); padding: 14px 16px; box-sizing: border-box; min-width: 0; }
  [hidden] { display: none !important; }
  h2 { margin: 0 0 10px; font-size: 16px; font-weight: 500; display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  h2 small, .quiet { color: var(--secondary-text-color); font-weight: 400; font-size: 13px; }
  .row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .row + .row, .gap { margin-top: 10px; }
  .grow { flex: 1; min-width: 0; }
  .cut { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  button { font: inherit; font-weight: 500; color: var(--primary-text-color); background: var(--secondary-background-color); border: 0; border-radius: 10px;
    min-height: 44px; padding: 0 14px; cursor: pointer; display: inline-flex; align-items: center; justify-content: center; gap: 8px; text-align: center; }
  button:disabled { opacity: .38; cursor: default; }
  button:not(:disabled):active { filter: brightness(.9); }
  button:focus-visible, select:focus-visible, input:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
  button.main { background: var(--primary-color); color: var(--text-primary-color, #fff); }
  button.danger { background: var(--error-color); color: #fff; }
  button.icon { min-width: 44px; padding: 0; }
  header button { background: none; color: inherit; }
  button[aria-pressed="true"] { background: var(--primary-color); color: var(--text-primary-color, #fff); }
  .even { display: grid; grid-auto-flow: column; grid-auto-columns: 1fr; gap: 8px; }
  .pair { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  #camera { padding: 0; overflow: hidden; }
  .view { position: relative; aspect-ratio: 16 / 9; background: #111; display: grid; place-items: center; color: #aaa; }
  .view img, .view canvas { user-select: none; -webkit-user-drag: none; position: absolute; inset: 0; width: 100%; height: 100%; object-fit: contain; }
  .view .picture { position: absolute; inset: 0; touch-action: pan-y; }
  .view canvas { touch-action: pan-y; cursor: grab; }
  .view canvas:focus-visible { outline: 2px solid var(--primary-color); outline-offset: -2px; }
  .view button { background: rgba(0,0,0,.55); color: #fff; }
  .view > button, .view > .tools { position: absolute; right: 8px; bottom: 8px; }
  #camera[data-pane="scene"] .view { aspect-ratio: 4 / 3; max-height: 70vh; background: radial-gradient(circle at 50% 35%, #3b424c, #1c2026); }
  .view .words { max-width: 80%; text-align: center; line-height: 1.4; z-index: 1; }
  .tabs { position: absolute; left: 8px; top: 8px; z-index: 1; display: flex; border-radius: 10px; overflow: hidden; }
  .tabs button { border-radius: 0; min-height: 40px; }
  .tabs button[aria-selected="true"] { background: var(--primary-color); color: var(--text-primary-color, #fff); }
  .layers { padding: 4px 12px 8px 16px; }
  .layers .what { min-height: 24px; }
  .layers button[aria-pressed="true"] { pointer-events: none; }
  #alert { border-color: var(--error-color); border-left-width: 5px; }
  #alert h2 { color: var(--error-color); justify-content: flex-start; margin-bottom: 4px; }
  #alert.over { border-color: var(--warning-color, #ffa600); }
  #alert.over h2 { color: inherit; }
  #alert * + h2 { margin-top: 14px; }
  .stage { font-size: 20px; font-weight: 500; }
  .percent { font-size: 30px; font-weight: 500; font-variant-numeric: tabular-nums; }
  .bar { height: 8px; border-radius: 4px; background: var(--secondary-background-color); overflow: hidden; margin: 8px 0; }
  .bar i { display: block; height: 100%; background: var(--primary-color); transition: width .5s; }
  .weight { background: none; min-height: 32px; padding: 0 6px; margin-left: -6px; font-size: 13px; font-weight: 400; color: var(--secondary-text-color); text-decoration: underline dotted; text-underline-offset: 3px; }
  .tray { display: grid; grid-template-columns: 34px 1fr auto; align-items: center; gap: 10px; min-height: 52px; }
  .tray + .tray { border-top: 1px solid var(--divider-color); }
  .spool { width: 32px; height: 32px; border-radius: 50%; border: 1px solid var(--divider-color); box-shadow: inset 0 0 0 9px var(--spool), inset 0 0 0 10px rgba(128,128,128,.5); }
  .good { color: var(--success-color, #2e7d32); } .bad { color: var(--error-color); }
  .heat { display: grid; grid-template-columns: minmax(64px, auto) 1fr auto; align-items: center; gap: 4px 10px; }
  .now { font-size: 20px; font-variant-numeric: tabular-nums; }
  input[type=number], select.field { font: inherit; min-height: 44px; box-sizing: border-box; border-radius: 10px; border: 1px solid var(--divider-color); padding: 0 10px;
    background: var(--card-background-color); color: var(--primary-text-color); }
  input[type=number] { width: 76px; text-align: right; }
  input[type=range] { appearance: none; -webkit-appearance: none; flex: 1; min-width: 80px; height: 44px; margin: 0; background: none; cursor: pointer; }
  input[type=range]::-webkit-slider-runnable-track { height: 6px; border-radius: 3px; background: var(--divider-color); }
  input[type=range]::-moz-range-track { height: 6px; border-radius: 3px; background: var(--divider-color); }
  input[type=range]::-webkit-slider-thumb { -webkit-appearance: none; width: 24px; height: 24px; margin-top: -9px; border-radius: 50%; background: var(--primary-color); }
  input[type=range]::-moz-range-thumb { width: 24px; height: 24px; border: 0; border-radius: 50%; background: var(--primary-color); }
  input[type=checkbox] { width: 22px; height: 22px; accent-color: var(--primary-color); flex: none; }
  label.check { display: flex; align-items: center; gap: 10px; min-height: 44px; cursor: pointer; }
  .fan { display: grid; grid-template-columns: 74px 1fr 44px; align-items: center; gap: 8px; }
  .pad { display: grid; grid-template-columns: repeat(3, 1fr) 14px 1fr; gap: 6px; max-width: 360px; margin: 12px auto 0; }
  .pad button { min-height: 54px; padding: 0 4px; font-size: 14px; }
  .file { display: grid; grid-template-columns: 1fr auto auto auto; align-items: center; gap: 6px; min-height: 52px; }
  .file + .file { border-top: 1px solid var(--divider-color); }
  .file.past { grid-template-columns: 56px 1fr auto; gap: 10px; padding: 6px 0; }
  .past .shot { width: 56px; height: 56px; padding: 0; min-height: 0; border-radius: 10px; overflow: hidden; color: var(--secondary-text-color); }
  .past .shot img { width: 100%; height: 100%; object-fit: contain; }
  .uses { display: flex; flex-wrap: wrap; gap: 2px 10px; font-size: 13px; color: var(--secondary-text-color); }
  .uses i { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 4px; border: 1px solid var(--divider-color); background: var(--spool); }
  .list { max-height: 330px; overflow: auto; }
  dialog { border: 0; border-radius: 16px; padding: 20px; width: min(440px, calc(100vw - 32px)); box-sizing: border-box; background: var(--card-background-color); color: var(--primary-text-color); }
  dialog::backdrop { background: rgba(0,0,0,.5); }
  dialog p { margin: 0 0 14px; font-size: 16px; line-height: 1.4; overflow-wrap: anywhere; }
  dialog video { width: 100%; border-radius: 8px; background: #000; margin-bottom: 12px; }
  .message { grid-column: 1 / -1; text-align: center; padding: 48px 16px; color: var(--secondary-text-color); }
`;

const escape = (text) =>
  String(text ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const MISSING = new Set([undefined, "unknown", "unavailable"]);
// A fault that is over is shown this long, unless it was read
const LATELY_MINUTES = 30;

const remembered = (what) => {
  try {
    return localStorage.getItem(`elegoo-remote-${what}`) === "yes";
  } catch {
    return false; // private browsing
  }
};
const remember = (what, yes) => {
  try {
    localStorage.setItem(`elegoo-remote-${what}`, yes ? "yes" : "no");
  } catch {
    /* private browsing: not remembered */
  }
};

const rgb = (color) => /^#[0-9a-f]{6}/i.test(color ?? "") && [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16));
/** How far apart two colours look, from 0; what is unknown is far from all. */
const apart = (one, other) => {
  const [a, b] = [rgb(one), rgb(other)];
  return a && b ? Math.hypot(...a.map((value, i) => value - b[i])) : 1000;
};

class ElegooRemote extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._printers = null;
    this._shown = {};
    this._step = 10;
    this._level = remembered("level");
    this._check = remembered("check");
    this._film = remembered("film");
    this._smooth = remembered("smooth");
    this._pane = remembered("scene") ? "scene" : "picture";
  }

  // --- What Home Assistant hands over ---

  set hass(hass) {
    const before = this._hass;
    this._hass = hass;
    if (!before) this._find();
    // The translations arrive after the first drawing, with new formatters.
    else if (before.formatEntityState !== hass.formatEntityState || before.localize !== hass.localize || this._ids?.some((id) => before.states[id] !== hass.states[id])) this._draw();
    const menu = this.shadowRoot.querySelector("ha-menu-button");
    if (menu) menu.hass = hass;
  }

  set narrow(narrow) {
    this._narrow = narrow;
    const menu = this.shadowRoot.querySelector("ha-menu-button");
    if (menu) menu.narrow = narrow;
  }

  connectedCallback() {
    this._visible = () => (document.hidden ? this._draw() : this._find());
    document.addEventListener("visibilitychange", this._visible);
    // Also tells the integration that someone is looking: it follows the printer closely.
    this._timer = setInterval(() => document.hidden || this._find(), 30000);
    if (this._hass) this._find();
  }

  disconnectedCallback() {
    document.removeEventListener("visibilitychange", this._visible);
    clearInterval(this._timer);
    const picture = this.shadowRoot.querySelector("#camera img");
    // The camera would go on sending otherwise
    if (picture) picture.src = "";
    this._leaveScene();
    this._shown = {};
    this.shadowRoot.innerHTML = "";
  }

  async _find() {
    if (!this.isConnected) return;
    try {
      const found = await this._hass.callWS({ type: "elegoo_printer/remote" });
      this._printers = found.printers;
    } catch {
      this._printers ??= [];
    }
    if (!this._printers.some((p) => p.entry_id === this._entry)) this._entry = this._printers[0]?.entry_id;
    this._ids = Object.values(this._printer?.entities ?? {});
    this._draw();
    this._recall();
  }

  // --- Reading ---

  get _printer() {
    return this._printers?.find((p) => p.entry_id === this._entry);
  }

  get _t() {
    return TEXTS[this._hass.locale?.language?.split("-")[0]] ?? TEXTS.en;
  }

  _id(key) {
    return this._printer?.entities[key];
  }

  _state(key) {
    return this._hass.states[this._id(key)];
  }

  /** The value of an entity, or undefined when there is none. */
  _value(key) {
    const value = this._state(key)?.state;
    return MISSING.has(value) ? undefined : value;
  }

  _words(key) {
    const state = this._state(key);
    return state ? this._hass.formatEntityState(state) : "";
  }

  /** A button of the integration can be pressed when it is not unavailable. */
  _can(key) {
    const state = this._state(key);
    return !!state && state.state !== "unavailable";
  }

  _number(value, digits = 0) {
    return Number(value).toLocaleString(this._hass.locale?.language, { maximumFractionDigits: digits });
  }

  _minutes(minutes) {
    const whole = Math.max(0, Math.round(minutes));
    return whole < 60 ? `${whole} min` : `${Math.floor(whole / 60)} h ${String(whole % 60).padStart(2, "0")}`;
  }

  // --- Drawing ---

  /** Replace the inside of an element, only when it changed. */
  _put(id, html) {
    if (this._shown[id] === html) return;
    const place = this.shadowRoot.getElementById(id);
    if (!place) return;
    // Not under the finger of someone typing or sliding
    const active = this.shadowRoot.activeElement;
    if (active?.matches("input, select") && place.contains(active)) return;
    this._shown[id] = html;
    place.innerHTML = html;
  }

  _draw() {
    if (!this._hass || !this._printers || !this.isConnected) return;
    if (!this.shadowRoot.querySelector("main")) this._frame();
    const t = this._t;
    this._put(
      "title",
      this._printers.length > 1
        ? `<select data-do="printer">${this._printers
            .map((p) => `<option value="${escape(p.entry_id)}"${p.entry_id === this._entry ? " selected" : ""}>${escape(p.title)}</option>`)
            .join("")}</select>`
        : `<ha-icon icon="mdi:printer-3d"></ha-icon><h1>${escape(this._printer?.title ?? "")}</h1>`,
    );
    const online = !!this._printer && this._state("stage")?.state !== "unavailable";
    this.shadowRoot.getElementById("stopall").hidden = !online;
    this.shadowRoot.getElementById("none").hidden = online;
    this._put("none", escape(this._printer ? t.offline : t.noPrinter));
    for (const section of this.shadowRoot.querySelectorAll("main section")) section.hidden = !online;
    if (!online) return;
    this._alert(t);
    this._look(t);
    this._print(t);
    this._filament(t);
    this._heat(t);
    this._air(t);
    this._move(t);
    this._files(t);
    this._history(t);
  }

  _frame() {
    const t = this._t;
    this.shadowRoot.innerHTML = `<style>${STYLE}</style>
      <header><ha-menu-button></ha-menu-button><div id="title" class="grow"></div>
        <button id="stopall" class="icon" data-do="emergency" title="${escape(t.emergency)}" aria-label="${escape(t.emergency)}"><ha-icon icon="mdi:alert-octagon"></ha-icon></button></header>
      <main><div id="none" class="message"></div>
        <div class="column"><section id="alert"></section><section id="camera"></section><section id="print"></section><section id="history"></section></div>
        <div class="column"><section id="filament"></section><section id="heat"></section><section id="air"></section></div>
        <div class="column third"><section id="move"></section><section id="files"></section></div></main>
      <dialog></dialog>`;
    this._shown = {};
    const menu = this.shadowRoot.querySelector("ha-menu-button");
    menu.hass = this._hass;
    menu.narrow = this._narrow;
    const root = this.shadowRoot;
    root.querySelector("main").addEventListener("click", (e) => this._click(e));
    root.querySelector("header").addEventListener("click", (e) => this._click(e));
    root.querySelector("main").addEventListener("change", (e) => this._change(e));
    root.querySelector("header").addEventListener("change", (e) => this._change(e));
    root.querySelector("main").addEventListener("input", (e) => {
      const shown = e.target.closest(".fan")?.querySelector("output");
      if (shown) shown.textContent = `${e.target.value} %`;
    });
  }

  _button(act, text, { icon = "", kind = "", data = "", can = true } = {}) {
    return `<button class="${kind}" data-do="${act}" data-with="${escape(data)}"${can ? "" : " disabled"}>${
      icon ? `<ha-icon icon="mdi:${icon}"></ha-icon>` : ""
    }${escape(text)}</button>`;
  }

  _alert(t) {
    const fault = this._value("fault");
    const told = [];
    const tell = (title, codes, advice, more = "") =>
      told.push(`<h2><ha-icon icon="mdi:alert"></ha-icon>${escape(title)} <small>${escape(codes.join(", "))}</small></h2><div>${escape(advice)}</div>${more}`);
    const { codes = [], last_fault, last_codes = [], last_time } = this._state("fault")?.attributes ?? {};
    const waiting = this._state("canvas_test");
    if (fault && fault !== "none") tell(this._words("fault"), codes, t.whatNow[fault] ?? "");
    else if (last_fault && this._read !== last_time) {
      const minutes = (Date.now() - Date.parse(last_time)) / 60000;
      if (minutes < LATELY_MINUTES)
        tell(
          this._fault(last_fault),
          last_codes,
          `${minutes < 1 ? t.justNow : t.ago(this._minutes(minutes))} ${t.gone}`,
          `<div class="row">${this._button("read", t.understood, { data: last_time })}</div>`,
        );
    }
    if (waiting?.state === "failed" && waiting.attributes.print_file)
      tell(waiting.attributes.print_file.replace(/\.gcode$/, ""), [], `${t.notStarted}. ${t.notStartedNow}`);
    const box = this.shadowRoot.getElementById("alert");
    box.hidden = !told.length;
    box.classList.toggle("over", !fault || fault === "none");
    this._put("alert", told.join(""));
  }

  /** A fault in the words of the integration. */
  _fault(fault) {
    return this._hass.localize(`component.elegoo_printer.entity.sensor.fault.state.${fault}`) || fault;
  }

  // --- The camera, and the print in 3D in its place ---

  _look(t) {
    const box = this.shadowRoot.getElementById("camera");
    const camera = this._state("chamber_camera");
    if (!box.firstElementChild) this._lookFrame(box, t);
    const pane = camera ? this._pane : "scene";
    box.dataset.pane = pane;
    for (const part of box.querySelectorAll("[data-pane-of]")) part.hidden = part.dataset.paneOf !== pane;
    for (const tab of box.querySelectorAll("[role=tab]")) {
      tab.setAttribute("aria-selected", String(tab.dataset.with === pane));
      tab.hidden = !camera;
    }
    this._camera(camera, pane, box);
    if (pane === "scene" && !document.hidden) this._scene(t, box);
  }

  _lookFrame(box, t) {
    const tab = (pane, words) => `<button role="tab" data-do="pane" data-with="${pane}">${escape(words)}</button>`;
    box.innerHTML = `<div class="view">
        <span data-pane-of="picture">${escape(t.noPicture)}</span>
        <div class="picture" data-pane-of="picture"><img alt=""></div>
        <button class="icon" id="lamp" data-pane-of="picture" data-do="light" title="${escape(t.light)}" aria-label="${escape(t.light)}"><ha-icon></ha-icon></button>
        <canvas data-pane-of="scene" tabindex="0" role="img" aria-label="${escape(t.turnIt)}"></canvas>
        <span id="words" class="words" data-pane-of="scene"></span>
        <div class="tabs" role="tablist">${tab("picture", t.camera)}${tab("scene", t.inside)}</div></div>
      <div class="layers" data-pane-of="scene"><div class="row what"><span class="grow cut" id="what"></span><button id="whole" class="weight" data-do="whole">${escape(t.whole)}</button></div>
        <div class="row"><button class="icon" data-do="build" title="${escape(t.play)}" aria-label="${escape(t.play)}"><ha-icon icon="mdi:play"></ha-icon></button>
          <input type="range" id="layer" min="1" max="1" value="1" aria-label="${escape(t.layer)}"><button id="live" data-do="live">${escape(t.live)}</button></div>
        <div class="quiet" id="at"></div></div>`;
    const picture = box.querySelector("img");
    picture.addEventListener("error", () => {
      picture.hidden = true;
      clearTimeout(this._again);
      this._again = setTimeout(() => {
        picture.dataset.token = "";
        this._draw();
      }, 10000);
    });
    picture.addEventListener("load", () => (picture.hidden = false));
    box.querySelector("#layer").addEventListener("input", (e) => {
      cancelAnimationFrame(this._building);
      this._layer = Number(e.target.value);
      this._layerShown();
    });
    // A finger across the camera goes on to the print in 3D, and back from under it
    let from = null;
    box.addEventListener("pointerdown", (e) => {
      const drags = e.target.closest("canvas, input");
      from = drags ? null : [e.clientX, e.clientY];
    });
    box.addEventListener("pointerup", (e) => {
      if (!from) return;
      const [x, y] = [e.clientX - from[0], e.clientY - from[1]];
      from = null;
      if (Math.abs(x) > 50 && Math.abs(x) > 2 * Math.abs(y)) this._turnTo(x < 0 ? "scene" : "picture");
    });
    box.addEventListener("pointercancel", () => (from = null));
  }

  _turnTo(pane) {
    if (pane === this._pane) return;
    this._pane = pane;
    remember("scene", pane === "scene");
    if (pane !== "scene") cancelAnimationFrame(this._building);
    this._draw();
  }

  _camera(camera, pane, box) {
    const lit = this._value("second_light");
    const button = box.querySelector("#lamp");
    if (lit === undefined) button.hidden = true;
    button.setAttribute("aria-pressed", String(lit === "on"));
    button.firstElementChild.setAttribute("icon", lit === "on" ? "mdi:lightbulb-on" : "mdi:lightbulb-outline");
    // The token changes every few minutes: the picture that is playing goes on with the old one.
    const picture = box.querySelector("img");
    const seen = camera && pane === "picture" && !document.hidden && camera.state !== "unavailable";
    const token = seen ? camera.entity_id : "";
    if (picture.dataset.token === token) return;
    picture.dataset.token = token;
    picture.src = token
      ? this._hass.hassUrl(`/api/camera_proxy_stream/${camera.entity_id}?token=${camera.attributes.access_token}`)
      : "";
  }

  get _running() {
    return this._can("pause_print") || this._can("resume_print") || this._can("stop_print");
  }

  /** Show the print that is running, the last one, or the one that was chosen. */
  async _scene(t, box) {
    const wanted = this._chosen ?? (this._running ? this._value("filename") : undefined);
    const asked = `${this._entry} ${wanted}`;
    const stale = Date.now() - (this._askedAt ?? 0);
    this._layerShown();
    // Again from time to time: a copy may be made in the meantime
    if (this._asking || (this._asked === asked && (this._scenePath || stale < 4000))) return;
    this._asking = true;
    if (this._asked !== asked) this._layer = undefined;
    this._asked = asked;
    this._askedAt = Date.now();
    try {
      const about = await this._hass.callWS({ type: "elegoo_printer/preview", entry_id: this._entry, ...(wanted ? { filename: wanted } : {}) });
      const path = about.lines?.split("?")[0];
      this._about3d = about;
      if (path && path !== this._scenePath) {
        this._words3d(box, this._preview ? "" : t.drawing);
        const { Preview, readLines } = await import(`./preview.js${new URL(import.meta.url).search}`);
        const answer = await fetch(this._hass.hassUrl(about.lines));
        if (!answer.ok) throw new Error(answer.statusText);
        const lines = readLines(await answer.arrayBuffer());
        if (!box.isConnected) return;
        this._preview ??= new Preview(box.querySelector("canvas"));
        this._preview.show(lines);
      }
      this._scenePath = path;
      if (this._preview) this._preview.colors = about.colors;
      this._words3d(box, path ? "" : about.reading ? t.readingLines : about.filename && this._running ? t.linesLater : t.noLines);
    } catch (error) {
      console.warn("elegoo-remote: no 3D view:", error);
      this._scenePath = undefined;
      this._words3d(box, /WebGL/.test(error?.message) ? t.noWebgl : t.noLines);
    } finally {
      this._asking = false;
      this._layerShown();
      clearTimeout(this._askAgain);
      if (!this._scenePath) this._askAgain = setTimeout(() => this.isConnected && this._draw(), 5000);
    }
  }

  _words3d(box, words) {
    box.querySelector("#words").textContent = words;
    box.querySelector("canvas").style.visibility = words ? "hidden" : "";
  }

  _leaveScene() {
    clearTimeout(this._askAgain);
    cancelAnimationFrame(this._building);
    this._preview?.close();
    this._preview = this._scenePath = this._asked = undefined;
  }

  /** The layer the printer is at; all of them for a print that is over. */
  get _liveLayer() {
    const layers = this._preview?.layers ?? 0;
    const file = this._about3d?.filename;
    if (!this._running || file !== this._value("filename")) return layers;
    return Math.min(layers, Number(this._value("current_layer") ?? 0));
  }

  _layerShown() {
    const box = this.shadowRoot.getElementById("camera");
    const ready = !!this._scenePath && !!this._preview;
    const layers = this._preview?.layers ?? 0;
    const live = this._liveLayer;
    const layer = ready ? (this._layer ?? live) : 0;
    if (ready) this._preview.layer = layer;
    const file = this._about3d?.filename ?? "";
    const t = this._t;
    box.querySelector(".layers").style.visibility = ready ? "" : "hidden";
    box.querySelector("#what").textContent = file.replace(/\.gcode$/, "");
    const back = box.querySelector("#whole");
    back.hidden = !this._chosen;
    back.textContent = this._running ? t.whole : t.latest;
    const slider = box.querySelector("#layer");
    slider.max = String(Math.max(1, layers));
    if (Number(slider.value) !== layer) slider.value = String(layer);
    const height = this._preview?.height(layer);
    box.querySelector("#at").textContent = `${t.layerOf(layer, layers)}${height ? ` · ${this._number(height, 1)} mm` : ""}`;
    const button = box.querySelector("#live");
    button.hidden = live >= layers;
    button.setAttribute("aria-pressed", String(this._layer === undefined));
  }

  /** Lay the layers one after the other, up to where the printer is. */
  _build() {
    cancelAnimationFrame(this._building);
    const end = this._liveLayer;
    if (!end) return;
    const long = Math.min(9000, 2500 + end * 40);
    const began = performance.now();
    const next = (now) => {
      const part = Math.min(1, (now - began) / long);
      this._layer = part < 1 ? Math.max(1, Math.round(part * end)) : undefined;
      this._layerShown();
      if (part < 1) this._building = requestAnimationFrame(next);
    };
    this._building = requestAnimationFrame(next);
  }

  _print(t) {
    const file = this._value("filename");
    const running = this._running;
    const percent = Number(this._value("percent_complete") ?? 0);
    const left = this._value("ticks_remaining");
    const layer = this._value("current_layer");
    const layers = this._value("total_layers");
    const test = this._state("canvas_test");
    const progress = running
      ? `<div class="cut gap">${escape(file)}</div>
         <div class="row"><span class="percent">${this._number(percent)} %</span><span class="grow quiet">${
           layers ? `${t.layer} ${escape(layer)} / ${escape(layers)}` : ""
         }${left === undefined ? "" : `<br>${this._minutes(this._inMinutes("ticks_remaining"))} ${t.left}`}</span></div>
         <div class="bar"><i style="width:${Math.min(100, Math.max(0, percent))}%"></i></div>
         <div class="even">${
           this._can("resume_print")
             ? this._button("press", t.resume, { icon: "play", kind: "main", data: "resume_print" })
             : this._button("press", t.pause, { icon: "pause", data: "pause_print", can: this._can("pause_print") })
         }${this._button("press", t.stop, { icon: "stop", data: "stop_print", can: this._can("stop_print") })}</div>`
      : test?.state === "running" && test.attributes.print_file
        ? `<div class="gap">${escape(t.checking)}</div><div class="cut">${escape(test.attributes.print_file)}</div>`
        : `<div class="quiet gap">${escape(t.nothing)}</div>`;
    this._put("print", `<h2>${escape(t.print)}</h2><div class="stage">${escape(this._words("stage"))}</div>${progress}`);
  }

  _inMinutes(key) {
    const state = this._state(key);
    const minutes = { s: 1 / 60, min: 1, h: 60, ms: 1 / 60000 };
    return Number(state.state) * (minutes[state.attributes.unit_of_measurement] ?? 1);
  }

  _filament(t) {
    const canvas = !!this._id("load_tray_a1");
    if (!canvas) {
      this._put(
        "filament",
        `<h2>${escape(t.filament)}${this._weight("spool_remaining", t)}</h2><div class="even">${this._button("press", t.load, { icon: "tray-arrow-down", data: "load_filament", can: this._can("load_filament") })}${this._button("press", t.unload, { icon: "tray-arrow-up", data: "unload_filament", can: this._can("unload_filament") })}</div>`,
      );
      return;
    }
    const active = Number(this._value("active_tray_id") ?? -1);
    const test = this._state("canvas_test");
    // Also after a tray was loaded by hand
    const results = test?.attributes ?? {};
    // The tray at the head can be loaded again: that is what a jam asks for.
    const trays = [1, 2, 3, 4].map((n) => {
      const name = this._value(`a${n}_name`);
      const color = this._value(`a${n}_color`) ?? "";
      const full = !!name && this._id(`load_tray_a${n}`);
      const loaded = active === n - 1 && this._value("filament_at_toolhead") !== "off";
      const result = results[`a${n}`];
      return `<div class="tray"><span class="spool" style="--spool:${/^#[0-9a-f]{6}$/i.test(color) ? color : "transparent"}"></span>
        <div class="grow"><div class="cut">A${n} · ${escape(name ?? t.empty)}</div><div class="quiet">${loaded ? `<span class="good">${escape(t.loaded)}</span> ` : ""}${
          result && result !== "empty" ? this._result(result, t) : ""
        }</div>${name ? this._weight(`spool_remaining_a${n}`, t) : ""}</div>
        ${this._button("press", t.load, { data: `load_tray_a${n}`, can: full && this._can(`load_tray_a${n}`) })}</div>`;
    });
    const refill = this._value("canvas_auto_refill");
    this._put(
      "filament",
      `<h2>${escape(t.filament)}</h2>${trays.join("")}
       <div class="pair gap">${this._button("press", t.unload, { icon: "tray-arrow-up", data: "unload_filament", can: this._can("unload_filament") })}${this._button(
         "press",
         test?.state === "running" ? `${t.testing}…` : t.test,
         { icon: "clipboard-play-outline", data: "test_canvas", can: this._can("test_canvas") && test?.state !== "running" },
       )}</div>
       ${refill === undefined ? "" : `<label class="check gap"><input type="checkbox" data-do="refill"${refill === "on" ? " checked" : ""}><span>${escape(t.refill)}</span></label>`}`,
    );
  }

  /** What is left on a spool, to press to put it right. */
  _weight(key, t) {
    if (!this._id(key)) return "";
    const grams = this._value(key);
    const words = grams === undefined ? t.weigh : t.leftOnSpool(this._number(grams));
    return `<button class="weight${grams !== undefined && Number(grams) < 50 ? " bad" : ""}" data-do="weigh" data-with="${key}">${escape(words)}</button>`;
  }

  async _weigh(key) {
    const t = this._t;
    const tray = /_a(\d)$/.exec(key)?.[1];
    const field = `<div class="row"><input type="number" id="grams" inputmode="decimal" min="0" max="10000" step="any" style="width:120px" value="${escape(Math.round(this._value(key) ?? 1000))}" aria-label="${escape(t.leftOver)}"> g</div>`;
    if (!(await this._ask(tray ? t.weighAsk(`A${tray}`) : t.weighAskOne, t.save, { more: field }))) return;
    const value = Number(this.shadowRoot.querySelector("dialog #grams").value);
    if (value >= 0) await this._call("number", "set_value", key, { value });
  }

  _result(result, t) {
    const own = { ok: t.ok, waiting: t.waiting, loading: t.testing, not_tested: t.notTested, no_answer: t.noAnswer, not_taken: t.notTaken, second_try: t.secondTry };
    const words = own[result] ?? this._fault(result);
    const kind = result === "ok" || result === "second_try" ? "good" : result in own && !["no_answer", "not_taken"].includes(result) ? "" : "bad";
    return `<span class="${kind}">${escape(words)}</span>`;
  }

  _heat(t) {
    const line = (name, now, key, presets) => {
      const target = this._state(key);
      if (!target) return "";
      const wanted = Number(target.state) || 0;
      return `<div class="heat gap"><span>${escape(name)}</span><span class="now">${this._value(now) === undefined ? "–" : `${this._number(this._value(now))} °C`}${
        wanted ? ` <small class="quiet">→ ${this._number(wanted)}</small>` : ""
      }</span>
        <input type="number" inputmode="numeric" data-do="heat" data-with="${key}" aria-label="${escape(`${t.target} ${name}`)}" min="${escape(target.attributes.min)}" max="${escape(target.attributes.max)}" value="${wanted}"${target.state === "unavailable" ? " disabled" : ""}></div>
        <div class="even gap">${[0, ...presets].map((value) => this._button("preset", value ? `${value}°` : t.off, { data: `${key}:${value}`, can: target.state !== "unavailable" })).join("")}</div>`;
    };
    const chamber = this._value("temp_of_box");
    this._put(
      "heat",
      `<h2>${escape(t.heat)}${chamber === undefined ? "" : `<small>${escape(t.chamber)} ${this._number(chamber)} °C</small>`}</h2>
       ${line(t.nozzle, "nozzle_temp", "target_nozzle_temp", [140, 220, 250])}${line(t.bed, "bed_temp", "target_bed_temp", [45, 60, 80])}`,
    );
  }

  _air(t) {
    const fans = [["model_fan", t.modelFan], ["auxiliary_fan", t.auxFan], ["box_fan", t.boxFan]]
      .filter(([key]) => this._state(key))
      .map(([key, name]) => {
        const state = this._state(key);
        const percent = state.state === "on" ? Math.round(state.attributes.percentage ?? 100) : 0;
        return `<div class="fan"><span>${escape(name)}</span><input type="range" min="0" max="100" step="5" value="${percent}" data-do="fan" data-with="${key}" aria-label="${escape(name)}"${
          state.state === "unavailable" ? " disabled" : ""
        }><output class="quiet">${percent} %</output></div>`;
      });
    const speed = this._state("print_speed");
    const speeds = (speed?.attributes.options ?? [])
      .map(
        (option) =>
          `<button data-do="speed" data-with="${escape(option)}" aria-pressed="${option === speed.state}" style="padding:0 4px;font-size:13px">${escape(t.speeds[option] ?? option)}</button>`,
      )
      .join("");
    this._put(
      "air",
      `<h2>${escape(t.fans)}</h2>${fans.join("")}${speeds ? `<div class="quiet gap">${escape(t.speed)}</div><div class="even gap">${speeds}</div>` : ""}`,
    );
  }

  _move(t) {
    const can = this._can("home_all");
    const go = (label, axis, sign, icon) =>
      `<button data-do="move" data-with="${axis}:${sign}" aria-label="${escape(label)}"${can ? "" : " disabled"}><ha-icon icon="mdi:${icon}"></ha-icon></button>`;
    const home = (key, text) => this._button("home", text, { icon: "home", data: key, can: this._can(key) });
    const gap = "<span></span>";
    const place = ["x", "y", "z"]
      .filter((axis) => this._value(`current_${axis}`) !== undefined)
      .map((axis) => `${axis.toUpperCase()} ${this._number(this._value(`current_${axis}`), 1)}`)
      .join(" · ");
    const checks = ["level_bed", "calibrate_vibration", "calibrate_heating", "self_check"]
      .filter((key) => this._state(key))
      .map((key) => this._button("home", this._name(key), { data: key, can: this._can(key) }))
      .join("");
    this._put(
      "move",
      `<h2>${escape(t.move)}<small>${escape(place)}</small></h2>
       <div class="even">${STEPS.map((mm) => `<button data-do="step" data-with="${mm}" aria-pressed="${mm === this._step}">${mm} mm</button>`).join("")}</div>
       <div class="pad">${gap}${go("Y +", "y", 1, "arrow-up")}${gap}${gap}${go(`Z ${t.up}`, "z", -1, "arrow-collapse-up")}
         ${go("X -", "x", -1, "arrow-left")}${this._button("home", "", { icon: "home", data: "home_all", can })}${go("X +", "x", 1, "arrow-right")}${gap}${home("home_z", "Z")}
         ${gap}${go("Y -", "y", -1, "arrow-down")}${gap}${gap}${go(`Z ${t.down}`, "z", 1, "arrow-collapse-down")}</div>
       <h2 class="gap" style="margin-top:18px">${escape(t.checks)}</h2><div class="pair">${checks}</div>`,
    );
  }

  /** The name of an entity, without that of its printer. */
  _name(key) {
    const state = this._state(key);
    const short = this._hass.entities?.[state.entity_id]?.name;
    if (short) return short;
    const device = this._hass.devices?.[this._hass.entities?.[state.entity_id]?.device_id];
    const name = state.attributes.friendly_name ?? "";
    const prefix = `${device?.name_by_user || device?.name || ""} `;
    return name.startsWith(prefix) ? name.slice(prefix.length) : name;
  }

  _files(t) {
    const files = this._state("print_file")?.attributes.options ?? [];
    const free = this._state("free_space");
    const idle = this._can("home_all");
    this._put(
      "files",
      `<h2>${escape(t.files)}<small>${free && !MISSING.has(free.state) ? `${escape(this._hass.formatEntityState(free))} ${escape(t.free)}` : ""}</small></h2>
       <div class="list">${
         files
           .map(
             (file) =>
               `<div class="file"><span class="cut" title="${escape(file)}">${escape(file.replace(/\.gcode$/, ""))}</span><button class="icon" data-do="show" data-with="${escape(file)}" title="${escape(t.show)}" aria-label="${escape(`${t.show} ${file}`)}"><ha-icon icon="mdi:cube-outline"></ha-icon></button>${this._button("start", t.printIt, { data: file, can: idle })}<button class="icon" data-do="remove" data-with="${escape(file)}" aria-label="${escape(`${t.remove} ${file}`)}"><ha-icon icon="mdi:delete-outline"></ha-icon></button></div>`,
           )
           .join("") || `<div class="quiet">${escape(t.noFiles)}</div>`
       }</div>`,
    );
  }

  /** Ask for the past prints again; they are too many for an entity. */
  async _recall() {
    if (!this._entry || document.hidden) return;
    try {
      const { prints } = await this._hass.callWS({ type: "elegoo_printer/prints", entry_id: this._entry });
      this._prints = prints;
      this._recalled = this._state("last_print");
      this._draw();
    } catch {
      /* The printer went away: the page says so by itself */
    }
  }

  _history(t) {
    if (this._recalled && this._recalled !== this._state("last_print")) {
      this._recalled = this._state("last_print");
      this._recall();
    }
    this._put("history", `<h2>${escape(t.history)}</h2><div class="list">${(this._prints ?? []).map((print) => this._past(print, t)).join("") || `<div class="quiet">${escape(t.noHistory)}</div>`}</div>`);
  }

  _past(print, t) {
    const words = { complete: t.complete, stopped: t.stopped, error: t.error }[print.result] ?? "";
    const when = print.ended ?? print.began;
    const day = when ? new Date(when).toLocaleDateString(this._hass.locale?.language, { day: "numeric", month: "short" }) : "";
    const video =
      print.timelapse === "ready"
        ? `<button class="icon" data-do="watch" data-with="${escape(print.task_id)}" title="${escape(t.watch)}" aria-label="${escape(`${t.watch} ${print.name}`)}"><ha-icon icon="mdi:play-circle-outline"></ha-icon></button>`
        : print.timelapse === "pictures"
          ? `<button class="icon" data-do="film" data-with="${escape(print.task_id)}" title="${escape(t.makeVideo)}" aria-label="${escape(`${t.makeVideo} ${print.name}`)}"${this._can("home_all") ? "" : " disabled"}><ha-icon icon="mdi:movie-plus-outline"></ha-icon></button>`
          : "";
    // The address of a picture is signed anew each time: the same one goes on
    const pictures = (this._pictures ??= new Map());
    const path = print.picture?.split("?")[0];
    if (path && !pictures.has(path)) pictures.set(path, this._hass.hassUrl(print.picture));
    const shot = path ? `<img alt="" loading="lazy" src="${escape(pictures.get(path))}">` : `<ha-icon icon="mdi:cube-outline"></ha-icon>`;
    const uses = (print.used ?? [])
      .map((one) => `<span title="${escape(one.name ?? "")}"><i style="--spool:${rgb(one.color) ? escape(one.color.slice(0, 7)) : "transparent"}"></i>${one.tray == null ? "" : `A${Number(one.tray) + 1} `}${this._number(one.grams, one.grams < 10 ? 1 : 0)} g</span>`)
      .join("");
    return `<div class="file past"><button class="shot" data-do="show" data-with="${escape(print.file ?? `${print.name}.gcode`)}" title="${escape(t.show)}" aria-label="${escape(`${t.show} ${print.name}`)}">${shot}</button>
      <div class="grow"><div class="cut">${escape(print.name)}</div><div class="quiet">${[
        words && `<span class="${{ complete: "good", error: "bad" }[print.result] ?? ""}">${escape(words)}</span>`,
        print.minutes === undefined ? "" : this._minutes(print.minutes),
        escape(day),
      ].filter(Boolean).join(" · ")}</div><div class="uses">${uses}</div></div>${video}</div>`;
  }

  // --- Acting ---

  _say(message) {
    this.dispatchEvent(new CustomEvent("hass-notification", { detail: { message }, bubbles: true, composed: true }));
  }

  _refusal(message) {
    return this._t.refusals.find(([pattern]) => pattern.test(message))?.[1] ?? message;
  }

  /** Ask before something that cannot be undone, or that needs an empty plate. */
  _ask(question, yes, { danger = false, more = "" } = {}) {
    const dialog = this.shadowRoot.querySelector("dialog");
    dialog.innerHTML = `<form method="dialog"><p>${escape(question)}</p>${more}<div class="even gap"><button value="no">${escape(this._t.cancel)}</button><button value="yes" class="${danger ? "danger" : "main"}">${escape(yes)}</button></div></form>`;
    dialog.returnValue = "no";
    dialog.showModal();
    return new Promise((resolve) => {
      dialog.addEventListener("close", () => resolve(dialog.returnValue === "yes"), { once: true });
    });
  }

  /** Call an entity's service. Home Assistant itself shows what goes wrong. */
  async _call(domain, service, key, data = {}) {
    try {
      await this._hass.callService(domain, service, { entity_id: this._id(key), ...data });
      return true;
    } catch {
      return false;
    }
  }

  /** Call an action of the integration, and show its answer if it is a no. */
  async _order(service, data) {
    try {
      const { response } = await this._hass.callWS({
        type: "call_service",
        domain: "elegoo_printer",
        service,
        service_data: { entry_id: this._entry, ...data },
        return_response: true,
      });
      if (response?.success) return true;
      this._say(this._refusal(response?.error ?? ""));
    } catch (error) {
      this._say(this._refusal(error?.message ?? String(error)));
    }
    return false;
  }

  async _click(event) {
    const button = event.target.closest("button[data-do]");
    if (!button || button.disabled) return;
    const t = this._t;
    const what = button.dataset.with;
    const wait = async (work) => {
      // Not twice for one impatient finger
      button.disabled = true;
      try {
        return await work;
      } finally {
        if (button.isConnected) button.disabled = false;
      }
    };
    switch (button.dataset.do) {
      case "press": {
        if (what === "stop_print" && !(await this._ask(t.stopAsk, t.stop, { danger: true }))) return;
        if (what === "test_canvas" && !(await this._ask(t.testAsk, t.test))) return;
        if (await wait(this._call("button", "press", what))) this._say(t.sent);
        return;
      }
      case "emergency":
        if (await this._ask(t.emergencyAsk, t.emergency, { danger: true })) await this._call("button", "press", "emergency_stop");
        return;
      case "home": {
        const heatOnly = what === "calibrate_heating";
        if (!heatOnly && !(await this._ask(t.plateAsk, t.yes))) return;
        if (await wait(this._call("button", "press", what))) this._say(t.sent);
        return;
      }
      case "light":
        await wait(this._call("light", "toggle", "second_light"));
        return;
      case "step":
        this._step = Number(what);
        this._draw();
        return;
      case "move": {
        const [axis, sign] = what.split(":");
        await wait(this._order("move_axis", { axis, distance: Number(sign) * this._step }));
        return;
      }
      case "speed":
        await wait(this._call("select", "select_option", "print_speed", { option: what }));
        return;
      case "preset": {
        const [key, value] = what.split(":");
        await wait(this._call("number", "set_value", key, { value: Number(value) }));
        return;
      }
      case "start":
        await this._start(what);
        return;
      case "remove":
        if (await this._ask(`${t.removeAsk} ${what}`, t.remove, { danger: true }))
          if (await wait(this._order("delete_file", { filename: what }))) await this._call("button", "press", "refresh_file_list");
        return;
      case "film":
        if (await this._ask(t.makeAsk, t.makeVideo)) if (await wait(this._order("make_timelapse", { task_id: what }))) this._say(t.videoSoon);
        return;
      case "pane":
        this._turnTo(what);
        return;
      case "show":
        this._chosen = what;
        if (this._state("chamber_camera")) this._turnTo("scene");
        this._draw();
        this.shadowRoot.getElementById("camera").scrollIntoView({ behavior: "smooth", block: "nearest" });
        return;
      case "whole":
        this._chosen = undefined;
        this._draw();
        return;
      case "live":
        cancelAnimationFrame(this._building);
        this._layer = undefined;
        this._draw();
        return;
      case "build":
        this._build();
        return;
      case "weigh":
        await this._weigh(what);
        return;
      case "read":
        this._read = what;
        this._draw();
        return;
      case "watch":
        await this._watch(what);
        return;
    }
  }

  async _change(event) {
    const field = event.target;
    const { do: act, with: what } = field.dataset;
    const { value } = field;
    if (act === "printer") {
      this._entry = value;
      this._shown = {};
      this._leaveScene();
      this._chosen = this._prints = undefined;
      this.shadowRoot.innerHTML = "";
      await this._find();
    } else if (act === "fan") {
      await this._call("fan", "set_percentage", what, { percentage: Number(value) });
    } else if (act === "heat" && value !== "") {
      await this._call("number", "set_value", what, { value: Number(value) });
    } else if (act === "refill") {
      await this._call("switch", field.checked ? "turn_on" : "turn_off", "canvas_auto_refill");
    }
    // Drawing was held back while it was in use
    field.blur();
    this._draw();
  }

  /** What a file is made of; nothing when the printer did not say. */
  async _about(file) {
    try {
      return await this._hass.callWS({ type: "elegoo_printer/file", entry_id: this._entry, filename: file });
    } catch {
      return { filaments: [] };
    }
  }

  /** The tray whose filament looks the most like the one a file was sliced for. */
  _alike({ t: tool, color }) {
    const trays = [1, 2, 3, 4].filter((n) => this._value(`a${n}_name`));
    const far = (n) => apart(color, this._value(`a${n}_color`)) + (n === tool + 1 ? 0 : 1);
    return trays.sort((one, other) => far(one) - far(other))[0];
  }

  async _start(file) {
    const t = this._t;
    const canvas = !!this._id("load_tray_a1");
    const film = !!this._id("home_all"); // a Centauri Carbon 2
    const { filaments = [], weights = [], grams } = await this._about(file);
    const several = filaments.length > 1;
    const choice = (tool, alike) =>
      `<select class="field" data-tool="${tool}">${several ? "" : `<option value="-1">${escape(t.automatic)}</option>`}${[1, 2, 3, 4]
        .map((n) => `<option value="${n - 1}"${n === alike ? " selected" : ""}>A${n} · ${escape(this._value(`a${n}_name`) ?? t.empty)}</option>`)
        .join("")}</select>`;
    const spool = (color) => `<span class="spool" style="--spool:${rgb(color) ? escape(color.slice(0, 7)) : "transparent"}"></span>`;
    const trays = !canvas
      ? ""
      : filaments.length
        ? filaments.map((one) => `<label class="tray">${spool(one.color)}<span class="grow cut">${escape(one.name || t.tray)}${weights[one.t] ? `<br><small class="quiet">${t.needs(this._number(weights[one.t], 1))}</small>` : ""}</span>${choice(one.t, this._alike(one))}</label>`).join("")
        : `<label class="row"><span class="grow">${escape(t.tray)}</span>${choice(0)}</label>`;
    const tick = (id, words, yes) => `<label class="check"><input type="checkbox" id="${id}"${yes ? " checked" : ""}>${escape(words)}</label>`;
    const more = `${trays}${tick("level", t.level, this._level)}${canvas ? tick("check", t.check, this._check) : ""}${film ? tick("film", t.film, this._film) + tick("smooth", t.smooth, this._smooth) : ""}`;
    const dialog = this.shadowRoot.querySelector("dialog");
    const answer = this._ask(`${file.replace(/\.gcode$/, "")} — ${t.printAsk}`, t.printIt, { more: `${more}<div class="bad" id="short" role="status"></div>` });
    const warn = () => (dialog.querySelector("#short").innerHTML = this._short(dialog, weights, grams).map(escape).join("<br>"));
    for (const field of dialog.querySelectorAll("[data-tool]")) field.addEventListener("change", warn);
    warn();
    if (!(await answer)) return;
    this._level = dialog.querySelector("#level").checked;
    this._check = !!dialog.querySelector("#check")?.checked;
    this._film = !!dialog.querySelector("#film")?.checked;
    this._smooth = !!dialog.querySelector("#smooth")?.checked;
    remember("level", this._level);
    if (canvas) remember("check", this._check);
    if (film) {
      remember("film", this._film);
      remember("smooth", this._smooth);
    }
    const chosen = [...dialog.querySelectorAll("[data-tool]")].map((field) => ({ t: Number(field.dataset.tool), tray: Number(field.value) }));
    const from = several ? { tool_map: chosen } : chosen[0]?.tray >= 0 ? { tray: chosen[0].tray } : {};
    if (await this._order("start_print", { filename: file, bed_leveling: this._level, ...(this._check ? { check_trays: true } : {}), ...(film ? { timelapse: this._film, plate_side: this._smooth ? "B" : "A" } : {}), ...from })) this._say(t.sent);
  }

  /** Say which spools will not last for a print, by the trays chosen for it. */
  _short(dialog, weights, whole) {
    const needed = new Map();
    const add = (key, grams) => needed.set(key, (needed.get(key) ?? 0) + (grams || 0));
    const fields = [...dialog.querySelectorAll("[data-tool]")];
    const total = whole ?? weights.reduce((sum, grams) => sum + grams, 0);
    for (const field of fields) if (Number(field.value) >= 0) add(`spool_remaining_a${Number(field.value) + 1}`, fields.length > 1 ? weights[field.dataset.tool] : total);
    if (!fields.length) add("spool_remaining", total);
    const words = [];
    for (const [key, grams] of needed) {
      const left = this._value(key);
      if (left === undefined || Number(left) >= grams) continue;
      const tray = /_a(\d)$/.exec(key)?.[1];
      words.push(this._t.short(tray ? `A${tray}` : this._t.filament, this._number(grams), this._number(left)));
    }
    return words;
  }

  async _watch(task) {
    const t = this._t;
    const dialog = this.shadowRoot.querySelector("dialog");
    dialog.innerHTML = `<form method="dialog"><p>${escape(t.loadingVideo)}</p><div class="even"><button value="no">${escape(t.close)}</button></div></form>`;
    dialog.showModal();
    const text = dialog.querySelector("p");
    try {
      const { url } = await this._hass.callWS({
        type: "media_source/resolve_media",
        media_content_id: `media-source://elegoo_printer/${this._entry}/${task}`,
      });
      const video = document.createElement("video");
      Object.assign(video, { src: this._hass.hassUrl(url), controls: true, autoplay: true, muted: true, playsInline: true, loop: true });
      text.replaceWith(video);
      dialog.addEventListener("close", () => video.removeAttribute("src"), { once: true });
    } catch (error) {
      text.textContent = this._refusal(error?.message ?? String(error));
    }
  }
}

if (!customElements.get("elegoo-remote")) customElements.define("elegoo-remote", ElegooRemote);
