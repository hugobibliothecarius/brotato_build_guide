"use strict";

const STORAGE_KEY = "brotato-build-guide";
const EXPANSIONS = { "abyssal-terrors": "Abyssal Terrors", "primal-dread": "Primal Dread" };
const ROMAN = { 1: "I", 2: "II", 3: "III", 4: "IV" };

/* Version of the files, such as "?v=1a2b3c", written in index.html by scripts/set_version.py. */
const VERSION = document.currentScript.src ? new URL(document.currentScript.src).search : "";
const MODES = { "danger-5": { name: "Danger 5", file: "./data/builds.json", address: "" }, endless: { name: "Endless", file: "./data/builds_endless.json", address: "endless" } };

/* Page state. The address keeps the mode, the character and the build, such as #brawler, #brawler--six-fists
   or #endless/brawler.
   Without a character, the page shows the grid. The browser keeps the expansions, the favorites and
   the last characters opened. */
const state = { mode: "danger-5", character: null, build: null, expansions: new Set(Object.keys(EXPANSIONS)), recent: [], favorites: [] };
const RECENT = 3;
const guides = {};  // data/builds.json and data/builds_endless.json, by mode. The second one loads when it is chosen.
let guide = null;   // the one of the chosen mode
const game = {};    // data/game.json, by name
let icons = null;   // assets/icons/icons.json. Without the icons folder, the page shows no icon.

const $ = id => document.getElementById(id);
const slug = name => name.toLowerCase().replace(/['’]/g, "").replace(/[^a-z0-9]+/g, "-");
const escapeHtml = text => String(text).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

/* Expansion filter. */
const owned = set => set === "base" || state.expansions.has(set);
const characters = () => guide.characters.filter(c => owned(game.characters[c.character].set));
/* The second list replaces the first one when a build needs an expansion that is left out. */
const buildsOf = entry => entry.builds.every(b => b.requires.every(owned)) ? entry.builds : entry.withoutExpansions;
const itemsOf = names => names.map(name => game.items[name]).filter(item => owned(item.set));

function loadChoices() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
    if (saved && Array.isArray(saved.expansions)) state.expansions = new Set(saved.expansions.filter(e => EXPANSIONS[e]));
    if (saved && Array.isArray(saved.recent)) state.recent = saved.recent.filter(name => game.characters[name]);
    if (saved && Array.isArray(saved.favorites)) state.favorites = saved.favorites.filter(name => game.characters[name]);
  } catch (e) { /* Storage unavailable: both expansions stay included, without recent characters or favorites. */ }
}
function saveChoices() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ expansions: [...state.expansions], recent: state.recent, favorites: state.favorites }));
  } catch (e) { /* Storage unavailable: the choice lasts until the page closes. */ }
}

/* Address of a character or of one of its builds. The first build is the default one. */
const address = (character, build, mode = state.mode) =>
  "#" + [MODES[mode].address, character && slug(character) + (build ? "--" + slug(build) : "")].filter(Boolean).join("/");
const inEndless = () => /^#endless(\/|$)/.test(location.hash);
const readMode = () => { state.mode = inEndless() ? "endless" : "danger-5"; };
/* The builds of the mode must be loaded first. */
function readAddress() {
  const [character, build] = location.hash.replace(/^#(endless(\/|$))?/, "").split("--");
  guide = guides[state.mode];
  const entry = guide.characters.find(c => slug(c.character) === character);
  state.character = entry ? entry.character : null;
  const found = entry && [...entry.builds, ...(entry.withoutExpansions || [])].find(b => slug(b.name) === build);
  state.build = found ? found.name : null;
}

/* Display pieces. */
function icon(part, name, className = "") {
  const place = icons && icons[part] && icons[part][name];
  if (place === undefined || place === null) return "";
  return '<span class="icon ' + className + '" aria-hidden="true" style="--x:' + place % icons.columns + ";--y:" + Math.floor(place / icons.columns) + '"></span>';
}
const row = (start, body, end = "") => '<li class="item">' + start + '<div class="item-body">' + body + "</div>" + end + "</li>";
const tierBadge = tier => '<span class="tier t' + tier + '">' + ROMAN[tier] + "</span>";
const note = text => text ? '<p class="muted small">' + escapeHtml(text) + "</p>" : "";
const rank = n => '<span class="rank" aria-hidden="true">' + n + "</span>";
const unlock = thing => /^(|-|default|unlocked by default)$/i.test(thing.unlockedBy) ? "" : note("Unlock: " + thing.unlockedBy);
const expansion = thing => thing.set === "base" ? "" : note(EXPANSIONS[thing.set]);

function weaponStats(weapon, tier) {
  const stats = weapon.tiers[tier];
  return "<p>Tier " + ROMAN[tier] + ": " + escapeHtml(stats.damage.replace(/(\d)\(/, "$1 (")) + ", every " + escapeHtml(stats.attackspeed) + ", range " + escapeHtml(stats.range) + ", crit " + escapeHtml(stats.crit.replace(" chance", "")) + "</p>";
}
const weaponSpecial = weapon => /^-?$/.test(weapon.special) ? "" : "<p>" + escapeHtml(weapon.special.replace(/\n/g, ". ")) + "</p>";
function weaponCard(name, count, size) {
  return '<li><span class="weapon">' + icon("weapons", name, size) + '<span class="count">' + count + "×</span></span><strong>" + term(name, name) + "</strong></li>";
}
/* An item looks the same everywhere: its tier is a color and a small number. */
const keyItem = item => '<li><button type="button" class="term t' + item.tier + '" data-term="' + escapeHtml(item.name) + '"><span class="frame">' + icon("items", item.name, "medium") + tierBadge(item.tier) +
  '</span><span class="item-name">' + escapeHtml(item.name) + "</span></button></li>";
/* An item outside the score: what it brings, then why this character needs it. */
const helpfulItem = ({ name, gives, reason }) => keyItem(game.items[name]).replace("</li>", '<p>' + escapeHtml(gives) + '<br><span class="muted">' + escapeHtml(reason) + "</span></p></li>");
/* Bonus of each class for six copies of the weapon. */
const classBonuses = weapon => weapon.classes.filter(c => game.classes[c])
  .map(c => note("6 " + c + ": " + game.classes[c].bonuses[6])).join("");
function upgradeRow(stat, i) {
  const values = game.upgrades[stat].tiers.map((v, t) => '<span class="t' + (t + 1) + '" title="Tier ' + ROMAN[t + 1] + '">+' + v + "</span>").join("");
  return row(rank(i + 1), "<strong>" + escapeHtml(stat) + "</strong>", '<span class="value tier-values small">' + values + "</span>");
}

/* Terms: each weapon or item named in a text, singular or plural, opens a tooltip. */
const IRREGULAR = { "Knives": "Knife", "Sharp Teeth": "Sharp Tooth" };
let termPattern = null;
function prepareTerms() {
  const names = [...Object.keys(game.weapons), ...Object.keys(game.items)].sort((a, b) => b.length - a.length);
  termPattern = new RegExp("(?<![\\w-])(" + names.map(n => n.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|") + ")(e?s)?(?![\\w-])|\\b(" + Object.keys(IRREGULAR).join("|") + ")\\b", "g");
}
const term = (name, text) => '<button type="button" class="term" data-term="' + escapeHtml(name) + '">' + escapeHtml(text) + "</button>";
function withTerms(text) {
  let html = "", end = 0;
  for (const found of text.matchAll(termPattern)) {
    html += escapeHtml(text.slice(end, found.index)) + term(found[1] || IRREGULAR[found[0]], found[0]);
    end = found.index + found[0].length;
  }
  return html + escapeHtml(text.slice(end));
}
/* Help on the sections. renderCharacter and renderBuild add the texts that depend on the character. */
const HELP = {
  helpful: "Items that offset a weakness or suit the character. They do not count in the strength or in the order of the builds.",
  strength: "Compared to this character’s best build at each wave. Not tested in game.</p><p>▲ Strong from 90%, = Average from 75%, ▼ Weak below." };
function tooltipHtml(name) {
  const weapon = game.weapons[name];
  if (!weapon) {
    const item = game.items[name];
    return '<p class="title">' + tierBadge(item.tier) + icon("items", name) + "<strong>" + escapeHtml(name) + "</strong></p>" +
      item.effects.map(e => "<p>" + escapeHtml(e) + "</p>").join("") + expansion(item) + unlock(item);
  }
  const tiers = Object.keys(weapon.tiers);
  return '<p class="title">' + icon("weapons", name) + "<strong>" + escapeHtml(name) + '</strong> <span class="muted">' + escapeHtml(weapon.classes.join(", ")) + "</span></p>" +
    [...new Set([tiers[0], tiers[tiers.length - 1]])].map(t => weaponStats(weapon, t)).join("") + weaponSpecial(weapon) + classBonuses(weapon) + expansion(weapon) + unlock(weapon);
}

let openTerm = null, closing = 0;
function showTooltip(button) {
  clearTimeout(closing);
  if (openTerm === button) return;
  hideTooltip();
  openTerm = button;
  const tip = $("tooltip");
  tip.innerHTML = button.dataset.help ? "<p>" + HELP[button.dataset.help] + "</p>" : tooltipHtml(button.dataset.term);
  tip.hidden = false;
  button.setAttribute("aria-describedby", "tooltip");
  /* Below the term, or above it when the space is too small. */
  const t = button.getBoundingClientRect(), box = tip.getBoundingClientRect();
  const below = t.bottom + 4 + box.height <= innerHeight - 8;
  tip.style.top = Math.max(8, below ? t.bottom + 4 : t.top - 4 - box.height) + "px";
  tip.style.left = Math.max(8, Math.min(t.left, document.documentElement.clientWidth - box.width - 8)) + "px";
}
function hideTooltip() {
  clearTimeout(closing);
  if (openTerm) openTerm.removeAttribute("aria-describedby");
  openTerm = null;
  $("tooltip").hidden = true;
}
/* The short delay lets the pointer reach the tooltip. */
const hideSoon = () => { clearTimeout(closing); closing = setTimeout(hideTooltip, 200); };
const termAt = event => event.target.closest(".term");
document.addEventListener("pointerover", event => {
  if (event.pointerType === "touch") return;
  if (termAt(event)) showTooltip(termAt(event));
  else if (event.target.closest("#tooltip")) clearTimeout(closing);
  else if (openTerm && openTerm !== document.activeElement) hideSoon();
});
document.addEventListener("focusin", event => { if (termAt(event)) showTooltip(termAt(event)); });
document.addEventListener("focusout", event => { if (termAt(event)) hideSoon(); });
document.addEventListener("click", event => {
  if (termAt(event)) showTooltip(termAt(event));
  else if (!event.target.closest("#tooltip")) hideTooltip();
});
document.addEventListener("keydown", event => { if (event.key === "Escape") hideTooltip(); });
document.addEventListener("scroll", hideTooltip, { passive: true });
window.addEventListener("resize", hideTooltip);

/* Screen 1. The first letter names the expansion of a character, so that the color is never alone. */
const badge = set => set === "base" ? "" : '<span class="badge ' + set + '" title="' + EXPANSIONS[set] + '"><span aria-hidden="true">' + EXPANSIONS[set][0] + '</span><span class="visually-hidden">' + EXPANSIONS[set] + "</span></span>";
const PINS = { favorite: ["Favorite", "★"], recent: ["Recent", ""] };
const card = (name, pin) => '<li><a href="' + address(name) + '">' + icon("characters", name, "portrait") + '<span class="name">' + escapeHtml(name) + "</span>" +
  badge(game.characters[name].set) + (pin ? '<span class="' + pin + '" title="' + PINS[pin][0] + '"><span aria-hidden="true">' + PINS[pin][1] + '</span><span class="visually-hidden">' + PINS[pin][0] + "</span></span>" : "") + "</a></li>";
function renderList() {
  const words = slug($("search").value).split("-").filter(Boolean);
  const found = characters().filter(c => words.every(word => slug(c.character).includes(word)));
  /* The characters are in alphabetical order, whatever their expansion. The favorites come first. Without any favorite, the last characters opened take their place,
     except during a search. The cards are really moved, so that the keyboard follows the order on the screen. */
  const names = found.map(c => c.character).sort((a, b) => a.localeCompare(b));
  const favorites = names.filter(name => state.favorites.includes(name));
  const recent = state.favorites.length || words.length ? [] : state.recent.filter(name => names.includes(name)).slice(0, RECENT);
  const pinned = [...favorites, ...recent], pin = favorites.length ? "favorite" : "recent";
  $("characters").innerHTML = pinned.map(name => card(name, pin)).join("") + names.filter(name => !pinned.includes(name)).map(name => card(name)).join("");
  $("clear").hidden = !$("search").value;
  $("shortcut").hidden = !!$("search").value;
  const total = guide.characters.length;
  $("found").textContent = (found.length < total ? found.length + " of " : "") + total + " characters";
  $("found").classList.toggle("visually-hidden", found.length === total);
  $("none").hidden = found.length > 0;
}

/* Screen 2. */
const TONES = { strength: ["Strengths", "pos", "▲"], weakness: ["Weaknesses", "neg", "▼"], rule: ["Special rules", "", "•"] };
const STATS_SHOWN = 6, KEY_ITEMS = 8, LABEL_LENGTH = 32;

/* The first short effects, such as +15% Dodge, that fit on one line: strengths first, with one weakness. */
function mainEffects(character) {
  const short = tone => character.effects.filter((e, i) => character.tones[i] === tone && /^[+-][\d.]+%? [A-Za-z ]{2,16}$/.test(e)).map(e => [tone, e]);
  const [good, bad] = [short("strength"), short("weakness")];
  let left = LABEL_LENGTH;
  return [good[0], bad[0], good[1], bad[1]].filter(Boolean).filter(([, e]) => (left -= e.length + 2) >= 0).slice(0, 3);
}
function renderFavorite(name) {
  const chosen = state.favorites.includes(name);
  $("favorite").setAttribute("aria-pressed", chosen);
  $("favorite").textContent = chosen ? "★" : "☆";
}
function renderCharacter(entry) {
  renderFavorite(entry.character);
  const character = game.characters[entry.character];
  $("name").textContent = entry.character;
  $("portrait").innerHTML = icon("characters", entry.character, "large");
  $("labels").innerHTML = mainEffects(character).map(([tone, e]) => '<li class="state-' + TONES[tone][1] + '">' + TONES[tone][2] + " " + escapeHtml(e) + "</li>").join("");
  $("origin").textContent = (EXPANSIONS[character.set] || "Base game") + ". " + character.unlockedBy + ".";
  HELP.favored = "Item tags: " + escapeHtml(character.tags.join(", ")) + ". Each item in the shop has a 5% chance to come from them.</p><p>These items have the best value for this build among the items with these tags.";
  $("effects").innerHTML = Object.entries(TONES).map(([tone, [title, color, sign]]) => {
    const effects = character.effects.filter((e, i) => character.tones[i] === tone);
    return effects.length ? '<div><h4 class="' + color + '"><span aria-hidden="true">' + sign + "</span> " + title + "</h4><ul>" +
      effects.map(e => "<li>" + withTerms(e) + "</li>").join("") + "</ul></div>" : "";
  }).join("");
  $("note").innerHTML = withTerms(entry.note);
  $("note").hidden = !entry.note;
}

/* Strength of a build at one wave, in percent of the best build of the character. */
function phaseBadge(phase) {
  const [color, sign, word] = phase.strength >= guide.meta.thresholds.strong ? ["pos", "▲", "Strong"] : phase.strength >= guide.meta.thresholds.average ? ["neu", "=", "Average"] : ["neg", "▼", "Weak"];
  return '<li class="state-' + color + '"><span class="muted">Wave ' + phase.at + '</span><strong><span aria-hidden="true">' + sign + "</span> " + phase.strength + '%<span class="visually-hidden">, ' + word + "</span></strong></li>";
}
/* Under the name of the build: its weapons, or the stat that protects it when it has no weapon. */
const buildHint = build => icons && build.weapons.length ? build.weapons.slice(0, 3).map(w => icon("weapons", w.name, "small")).join("") :
  build.weapons.length ? "" : escapeHtml(build.name.split(" and ").pop());
const percent = (value, isPercent) => value + (isPercent ? "%" : "");
function breakdownRow(line) {
  const part = value => "<td>" + (value ? (value > 0 ? "+" : "−") + percent(Math.abs(value), line.percent) : "–") + "</td>";
  return '<tr><th scope="row">' + escapeHtml(line.stat) + "</th>" + part(line.character) + part(line.weapons) + part(line.upgrades) + "<td><strong>" + percent(line.total, line.percent) + "</strong></td></tr>";
}
function renderBuild(entry) {
  const builds = buildsOf(entry), chosen = Math.max(0, builds.findIndex(b => b.name === state.build)), build = builds[chosen];
  $("tabs").hidden = builds.length < 2;
  $("tabs").innerHTML = builds.map((b, i) =>
    '<button type="button" role="tab" id="tab-' + i + '" aria-controls="build" aria-selected="' + (i === chosen) + '" tabindex="' + (i === chosen ? 0 : -1) +
    '" aria-label="Build ' + (i + 1) + ", " + b.strength + "%, " + escapeHtml(b.name) + '" data-build="' + escapeHtml(b.name) + '">Build ' + (i + 1) +
    ' · <span class="percent">' + b.strength + '%</span><span class="hint-icons">' + buildHint(b) + "</span></button>").join("");
  $("build").setAttribute("aria-labelledby", "tab-" + chosen);

  const many = build.weapons.length > 2;
  $("weapons").classList.toggle("many", many);
  $("weapons").innerHTML = build.weapons.map(w => weaponCard(w.name, w.count, many ? "medium" : "large")).join("") ||
    "<li><div><strong>No weapon</strong> " + escapeHtml(build.name) + "</div></li>";
  $("weapon-notes").innerHTML = (build.classes.length ? '<p class="muted">' + build.classes.map(c => c.count + " " + escapeHtml(c.name) + ": " + escapeHtml(c.bonus)).join(" · ") + "</p>" : "") +
    (build.start ? '<p class="muted">Start with ' + term(build.start, build.start) + "." +
      (build.lateWeapons.length ? " Later in the run: " + build.lateWeapons.map(w => term(w, w)).join(", ") + "." : "") + "</p>" : "");
  $("stats").innerHTML = build.upgrades.slice(0, STATS_SHOWN).map((stat, i) =>
    "<li><span><b>" + (i + 1) + "</b>" + escapeHtml(stat) + '</span><span class="value muted">' + escapeHtml((build.targets[stat] || "").replace(/^(.*) \(cap\)$/, "max $1")) + "</span></li>").join("");
  const last = build.phases[build.phases.length - 1].at;
  const more = build.upgrades.length - STATS_SHOWN;
  HELP.stats = "In order of priority, with the values to reach by wave " + last + "." + (more > 0 ? "</p><p>+" + more + " more in Details." : "");
  $("note-weight").hidden = state.mode !== "endless";
  const core = itemsOf(build.items.core);
  $("core").innerHTML = core.slice(0, KEY_ITEMS).map(keyItem).join("");
  $("tardigrade").hidden = build.tardigrade !== "buy";
  $("tardigrade").innerHTML = "Also buy " + term("Tardigrade", "Tardigrade") + " (blocks 1 hit/wave).";
  const banned = game.characters[state.character].banned;
  const economy = (guide.meta.economy || []).filter(name => !build.items.core.includes(name) && !banned.items.includes(name)
    && !game.items[name].tags.some(tag => banned.groups.includes(tag)));
  HELP.tiers = "These items add the most to the fight. I to IV: tier of the item." +
    (build.tardigrade === "buy" ? "</p><p>Tardigrade blocks one hit per wave. It is recommended for almost every Endless build." : "") +
    (economy.length ? "</p><p>For materials and experience, with any character:</p><ul><li>" + economy.map(name =>
      "<strong>" + escapeHtml(name) + "</strong>: " + escapeHtml(game.items[name].effects.join(", "))).join("</li><li>") + "</li></ul><p>" : "");
  $("phases").innerHTML = build.phases.map(phaseBadge).join("");

  $("build-name").textContent = build.name;
  $("summary").innerHTML = withTerms(build.summary);
  $("plan").innerHTML = build.phases.map(phase => "<li><h4>Waves " + escapeHtml(phase.waves) + ' <span class="muted">' + escapeHtml(phase.goal) + "</span></h4><dl>" +
    phase.steps.map(step => step.split(/: (.*)/)).map(([action, what]) => "<div><dt>" + escapeHtml(action) + "</dt><dd>" + withTerms(what) + "</dd></div>").join("") + "</dl></li>").join("");
  $("upgrades").innerHTML = build.upgrades.map(upgradeRow).join("");
  $("good").innerHTML = [...core.slice(KEY_ITEMS), ...itemsOf(build.items.good)].map(keyItem).join("");
  $("helpful").innerHTML = build.helpful.map(helpfulItem).join("");
  $("helpful-box").hidden = !build.helpful.length;
  $("favored").innerHTML = itemsOf(build.items.favored).map(keyItem).join("");
  $("favored-box").hidden = !$("favored").innerHTML;
  $("avoid-stats").hidden = !build.avoidStats.length;
  $("avoid-stats").innerHTML = '<span class="muted">Upgrades:</span> ' + escapeHtml(build.avoidStats.join(", "));
  $("avoid").innerHTML = itemsOf([...build.avoidItems, ...(build.tardigrade === "avoid" ? ["Tardigrade"] : [])]).map(keyItem).join("");
  $("avoid-reason").hidden = build.tardigrade !== "avoid";
  $("parameters").innerHTML = [["Mode", MODES[state.mode].name], ["Waves measured", guide.meta.waves.join(", ")],
    ["Upgrade strategy", "Best gain first, " + build.upgradeCount + " tier II upgrades, items included"], ["Game version", guide.meta.gameVersion]]
    .map(([key, value]) => "<div><dt>" + key + "</dt><dd>" + escapeHtml(value) + "</dd></div>").join("");
  HELP.breakdown = "Estimated values at wave " + last + ". “Character” includes levels, waves and converted stats.";
  $("breakdown").innerHTML = build.stats.map(breakdownRow).join("");
  $("why").innerHTML = build.why.map(reason => "<li>" + withTerms(reason) + "</li>").join("");
}

function render() {
  hideTooltip();
  for (const id of Object.keys(EXPANSIONS)) $(id).setAttribute("aria-pressed", state.expansions.has(id));
  $("game-version").textContent = guide.meta.gameVersion;
  $("generated").textContent = guide.meta.generated;
  $("mode-name").textContent = MODES[state.mode].name;
  const entry = guide.characters.find(c => c.character === state.character);
  document.querySelectorAll(".modes").forEach(nav => {
    nav.innerHTML = Object.entries(MODES).map(([mode, { name }]) =>
      '<a href="' + address(state.character, "", mode) + '"' + (mode === state.mode ? ' aria-current="true"' : "") + ">" + name + "</a>").join("");
  });
  document.querySelector(".back").setAttribute("href", address());
  const missing = entry && !owned(game.characters[entry.character].set);
  const shown = entry && !missing;
  $("message").hidden = !missing;
  if (missing) $("message").textContent = entry.character + " needs the expansion " + EXPANSIONS[game.characters[entry.character].set] + ".";
  $("list-screen").hidden = shown;
  $("character-screen").hidden = !shown;
  document.title = (shown ? entry.character + " – " : "") + (state.mode === "endless" ? "Endless – " : "") + "Brotato Build Guide";
  if (shown && state.recent[0] !== entry.character) {
    state.recent = [entry.character, ...state.recent.filter(name => name !== entry.character)].slice(0, 2 * RECENT);
    saveChoices();
  }
  if (shown) { renderCharacter(entry); renderBuild(entry); } else renderList();
}

/* Links between the two screens. The Back button of the browser returns to the grid, at the same place.
   The place is counted from the top of the grid, because the recent characters above it change. */
let listScroll = null;
history.scrollRestoration = "manual";
function go(hash) {
  const before = state.character;
  if (!before) listScroll = scrollY && scrollY - $("characters").offsetTop;
  history.pushState(null, "", hash);
  follow(before);
}
async function follow(before) {
  readMode();
  if (!guides[state.mode] && !await loadMode()) return;
  readAddress();
  render();
  if (state.character === before) return;
  scrollTo(0, state.character || !listScroll ? 0 : listScroll + $("characters").offsetTop);
  if (state.character) $("name").focus({ preventScroll: true });
  else if (before) $("characters").querySelector('[href="' + address(before) + '"]')?.focus({ preventScroll: true });
}
document.addEventListener("click", event => {
  const link = event.target.closest('a[href^="#"]');
  if (!link || !guide || event.ctrlKey || event.metaKey || event.shiftKey) return;
  event.preventDefault();
  go(link.getAttribute("href"));
});
window.addEventListener("popstate", () => { if (guide) follow(state.character); });

$("search").addEventListener("input", () => { if (guide) renderList(); });
$("search").addEventListener("keydown", event => {
  const first = $("characters").querySelector("a");
  if (event.key === "Enter" && $("search").value && first) go(first.getAttribute("href"));
  /* Escape clears the search and leaves the field. An open tooltip closes first. */
  if (event.key !== "Escape" || event.isComposing || openTerm) return;
  event.preventDefault();
  $("search").value = "";
  if (guide) renderList();
  $("search").blur();
});
document.addEventListener("keydown", event => {
  if (event.key !== "/" || event.ctrlKey || event.metaKey || event.altKey || $("list-screen").hidden || event.target.closest("input")) return;
  event.preventDefault();
  $("search").focus();
});
$("clear").addEventListener("click", () => {
  $("search").value = "";
  renderList();
  $("search").focus();
});
$("reset").addEventListener("click", () => {
  $("search").value = "";
  state.expansions = new Set(Object.keys(EXPANSIONS));
  saveChoices();
  render();
  $("search").focus();
});
function openBuild(button) {
  const first = button === $("tabs").firstElementChild;
  history.replaceState(null, "", address(state.character, first ? "" : button.dataset.build));
  readAddress();
  render();
  $("tabs").querySelector('[aria-selected="true"]').focus({ preventScroll: true });
}
$("favorite").addEventListener("click", () => {
  const name = state.character, others = state.favorites.filter(n => n !== name);
  state.favorites = others.length < state.favorites.length ? others : [...others, name];
  saveChoices();
  renderFavorite(name);
});
$("close-details").addEventListener("click", () => {
  const box = $("details"), title = box.querySelector("summary");
  box.open = false;
  title.scrollIntoView({ block: "center" });
  title.focus({ preventScroll: true });
});
$("tabs").addEventListener("click", event => { if (event.target.closest("button")) openBuild(event.target.closest("button")); });
$("tabs").addEventListener("keydown", event => {
  const tabs = [...$("tabs").children], now = tabs.indexOf(event.target.closest("button"));
  const next = { ArrowRight: (now + 1) % tabs.length, ArrowLeft: (now + tabs.length - 1) % tabs.length, Home: 0, End: tabs.length - 1 }[event.key];
  if (next === undefined) return;
  event.preventDefault();
  openBuild(tabs[next]);
});
for (const id of Object.keys(EXPANSIONS)) {
  $(id).addEventListener("click", () => {
    if (!state.expansions.delete(id)) state.expansions.add(id);
    saveChoices();
    if (guide) render();
  });
}

async function load(file) {
  const response = await fetch(file + VERSION);
  if (!response.ok) throw new Error(file + ": " + response.status);
  return response.json();
}
function showError(error) {
  console.error(error);
  $("message").textContent = "The builds could not be loaded. Reload the page to try again.";
  $("message").hidden = false;
}
async function loadMode() {
  const mode = state.mode;
  try {
    guides[mode] = await load(MODES[mode].file);
    return mode === state.mode;
  } catch (error) { showError(error); return false; }
}
readMode();
Promise.all([loadMode(), load("./data/game.json"), load("./assets/icons/icons.json").catch(() => null)]).then(([ready, data, places]) => {
  if (!ready) return;
  icons = places;
  if (icons) {
    document.documentElement.style.setProperty("--icons", 'url("' + new URL("./assets/icons/icons.webp" + VERSION, document.baseURI) + '")');
    document.documentElement.style.setProperty("--icon-columns", icons.columns);
    document.documentElement.style.setProperty("--icon-rows", icons.rows);
  }
  const byName = (list, key = "name") => Object.fromEntries(list.map(x => [x[key], x]));
  for (const part of ["characters", "weapons", "items", "classes"]) game[part] = byName(data[part]);
  game.upgrades = byName(data.upgrades, "stat");
  prepareTerms();
  loadChoices();
  readAddress();
  render();
}).catch(showError);
