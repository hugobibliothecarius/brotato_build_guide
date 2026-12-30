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
const tierBadge = tier => '<span class="tier t' + tier + '">' + ROMAN[tier] + "</span>";
const note = text => text ? '<p class="muted small">' + escapeHtml(text) + "</p>" : "";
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
/* An item of the shop. The background has the color of the tier. A key item has a star.
   The first letter of an expansion marks its items, as on the characters.
   The tooltip gives the reason. */
const KEY_STAR = '<span class="star" aria-hidden="true">★</span>';
function shopItem(item, { reason, key, folded }, badge = "") {
  return '<li' + (folded ? ' class="folded"' : "") + '><button type="button" class="term t' + item.tier + '" data-term="' + escapeHtml(item.name) + '" data-reason="' + escapeHtml(reason) + '"><span class="frame">' + icon("items", item.name, "medium") + (key ? KEY_STAR : "") + setBadge(item.set) + badge + '</span><span class="item-name">' + escapeHtml(item.name) + "</span>" +
    (key ? '<span class="visually-hidden">, key item</span>' : "") + "</button></li>";
}
/* Why to buy an item. The shop offers an item more often when it shares a tag with the character. */
const fullReason = ({ name, reason }) => reason + (game.items[name].tags.some(tag => game.characters[state.character].tags.includes(tag)) ? ". The shop offers it more often to this character" : "");
/* The items to buy, by tier: one grid, the key items first, then the others, both in alphabetical order.
   The order of the list, by priority, chooses the items that show first. */
function shopTiers(shop) {
  const entries = Object.fromEntries(shop.map(entry => [entry.name, { ...entry, reason: fullReason(entry) }]));
  const items = itemsOf(Object.keys(entries));
  return guide.meta.tierWaves.map((wave, i) => {
    const shown = items.filter(item => Number(item.tier) === i + 1);
    shown.slice(TIER_FIRST).forEach(item => { entries[item.name].folded = true; });
    shown.sort((a, b) => !!entries[b.name].key - !!entries[a.name].key || a.name.localeCompare(b.name));
    return shown.length ? '<section><h4 id="tier-' + (i + 1) + '"><span class="tier t' + (i + 1) + '">Tier ' + ROMAN[i + 1] + '</span> <span class="muted">from wave ' + wave + '</span></h4><ul class="shop" id="shop-' + (i + 1) + '" aria-labelledby="tier-' + (i + 1) + '">' +
      shown.map(item => shopItem(item, entries[item.name])).join("") + "</ul>" +
      (shown.length > TIER_FIRST ? '<button type="button" class="more" data-tier="' + (i + 1) + '" aria-controls="shop-' + (i + 1) + '"></button>' : "") + "</section>" : "";
  }).join("");
}
/* A tier shows its first items, then all of them on request. The choice stays for the other builds and characters. */
const TIER_FIRST = 12, openTiers = new Set();
function foldTier(button) {
  const open = openTiers.has(button.dataset.tier), items = [...$(button.getAttribute("aria-controls")).children];
  items.forEach(item => { item.hidden = !open && item.classList.contains("folded"); });
  button.setAttribute("aria-expanded", open);
  button.textContent = open ? "Show fewer" : "Show " + (items.length - TIER_FIRST) + " more";
}
const avoidedBy = build => [...(build.tardigrade === "avoid" ? ["Tardigrade"] : []), ...build.avoidItems];
const avoidReason = name => name === "Tardigrade" ? "self-damage breaks its protection" : "it makes this build weaker";

/* Search of an item among all those of the shop, whether the build wants them or not, so that each item gets an answer.
   The items without a price, such as Broken Mirror, never come from the shop. */
const RESULTS = 10;
let shownBuild = null;
const VERDICTS = { buy: ["pos", "✓", "Recommended"], avoid: ["neg", "✕", "Avoid"], no: ["muted", "–", "Not recommended for this build"] };
function verdict(item) {
  const target = shownBuild.shop.find(entry => entry.name === item.name), banned = game.characters[state.character].banned;
  if (!owned(item.set)) return ["no", "Needs the expansion " + EXPANSIONS[item.set] + ", left out by your filters"];
  if (target) return ["buy", fullReason(target)];
  if (banned.items.includes(item.name) || item.tags.some(tag => banned.groups.includes(tag))) return ["no", "The shop does not offer it to this character"];
  if (avoidedBy(shownBuild).includes(item.name)) return ["avoid", avoidReason(item.name)[0].toUpperCase() + avoidReason(item.name).slice(1)];
  return ["no", "No rule of this guide calls for it"];
}
function resultRow(item) {
  const [kind, reason] = verdict(item), [color, sign, word] = VERDICTS[kind];
  return '<li><span class="frame t' + item.tier + '">' + icon("items", item.name, "medium") + (shownBuild.shop.some(entry => entry.key && entry.name === item.name) ? KEY_STAR : "") + setBadge(item.set) + tierBadge(item.tier) + "</span><div><strong>" + escapeHtml(item.name) + '</strong><p class="' + color + '"><span aria-hidden="true">' + sign + "</span> " + word + "</p>" +
    "<p>" + escapeHtml(reason) + ".</p>" + '<p class="muted">' + escapeHtml([...item.effects, EXPANSIONS[item.set]].filter(Boolean).join(" · ")) + "</p></div></li>";
}
/* The names that start with the search come first. */
function renderItemSearch() {
  const words = wordsOf($("item-search").value), searching = words.length > 0, block = $("shop-block");
  const starts = item => slug(item.name).startsWith(words.join("-"));
  const found = searching ? Object.values(game.items).filter(item => Number(item.price) > 1 && matches(item.name, words))
    .sort((a, b) => starts(b) - starts(a) || a.name.localeCompare(b.name)) : [];
  if (searching) hideTooltip();
  const begins = searching && !block.classList.contains("searching");
  block.classList.toggle("searching", searching);
  $("item-results").hidden = !found.length;
  $("item-results").innerHTML = found.slice(0, RESULTS).map(resultRow).join("");
  $("item-found").textContent = !searching ? "" : !found.length ? "No shop item has this name. Check the spelling." :
    found.length > RESULTS ? RESULTS + " of " + found.length + " items. Type more letters." : found.length + (found.length > 1 ? " items" : " item");
  /* On a touch screen, the field goes to the top: the answer stays above the keyboard. */
  if (begins && matchMedia("(hover: none)").matches) block.scrollIntoView();
}

/* Bonus of each class for six copies of the weapon. */
const classBonuses = weapon => weapon.classes.filter(c => game.classes[c])
  .map(c => note("6 " + c + ": " + game.classes[c].bonuses[6])).join("");
/* A stat to raise: its rank, the value to reach, then what an upgrade of each tier gives. */
function statRow(stat, target) {
  const values = game.upgrades[stat].tiers.map((v, t) => '<span class="t' + (t + 1) + '" title="Tier ' + ROMAN[t + 1] + '">+' + v + "</span>").join("");
  return "<li><span>" + escapeHtml(stat) + (/\(cap\)$/.test(target) ? " max" : "") + " <strong>" + escapeHtml((target || "").replace(" (cap)", "")) + '</strong></span><span class="tier-values">' + values + "</span></li>";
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
  shop: "By tier, from the first items that the shop offers to the last ones. The wave is the first shop where the tier can appear. In each tier, the key items come first, then the others, in alphabetical order. The items that show first are the best for this build.</p><p>★ Key items: those that add the most to the fight, eight at most for the build.",
  strength: "Compared to this character’s best build at each wave. Not tested in game.</p><p>▲ Strong from 90%, = Average from 75%, ▼ Weak below." };
function tooltipHtml(name, reason) {
  const weapon = game.weapons[name];
  if (!weapon) {
    const item = game.items[name];
    return '<p class="title">' + tierBadge(item.tier) + icon("items", name) + "<strong>" + escapeHtml(name) + "</strong></p>" +
      item.effects.map(e => "<p>" + escapeHtml(e) + "</p>").join("") + (reason ? '<p class="reason">' + escapeHtml(reason) + ".</p>" : "") + expansion(item) + unlock(item);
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
  tip.innerHTML = button.dataset.help ? "<p>" + HELP[button.dataset.help] + "</p>" : tooltipHtml(button.dataset.term, button.dataset.reason);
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
const setBadge = set => set === "base" ? "" : '<span class="badge ' + set + '" title="' + EXPANSIONS[set] + '"><span aria-hidden="true">' + EXPANSIONS[set][0] + '</span><span class="visually-hidden">' + EXPANSIONS[set] + "</span></span>";
const PINS = { favorite: ["Favorite", "★"], recent: ["Recent", ""] };
const card = (name, pin) => '<li><a href="' + address(name) + '">' + icon("characters", name, "portrait") + '<span class="name">' + escapeHtml(name) + "</span>" +
  setBadge(game.characters[name].set) + (pin ? '<span class="' + pin + '" title="' + PINS[pin][0] + '"><span aria-hidden="true">' + PINS[pin][1] + '</span><span class="visually-hidden">' + PINS[pin][0] + "</span></span>" : "") + "</a></li>";
function renderList() {
  const words = wordsOf($("search").value);
  const found = characters().filter(c => matches(c.character, words));
  /* The characters are in alphabetical order, whatever their expansion. The favorites come first. Without any favorite, the last characters opened take their place,
     except during a search. The cards are really moved, so that the keyboard follows the order on the screen. */
  const names = found.map(c => c.character).sort((a, b) => a.localeCompare(b));
  const favorites = names.filter(name => state.favorites.includes(name));
  const recent = state.favorites.length || words.length ? [] : state.recent.filter(name => names.includes(name)).slice(0, RECENT);
  const pinned = [...favorites, ...recent], pin = favorites.length ? "favorite" : "recent";
  $("characters").innerHTML = pinned.map(name => card(name, pin)).join("") + names.filter(name => !pinned.includes(name)).map(name => card(name)).join("");
  const total = guide.characters.length;
  $("found").textContent = (found.length < total ? found.length + " of " : "") + total + " characters";
  $("found").classList.toggle("visually-hidden", found.length === total);
  $("none").hidden = found.length > 0;
}

/* A search field: its clear button and its shortcut take turns. Escape clears the search and leaves the field. An open tooltip closes first. */
function searchField(input, clear, search, enter) {
  const update = () => {
    clear.hidden = !input.value;
    input.parentElement.querySelector(".shortcut").hidden = !!input.value;
    if (guide) search();
  };
  const empty = () => { input.value = ""; update(); };
  input.addEventListener("input", update);
  input.addEventListener("keydown", event => {
    if (event.key === "Enter" && !event.isComposing && input.value) enter();
    if (event.key !== "Escape" || event.isComposing || openTerm) return;
    event.preventDefault();
    empty();
    input.blur();
  });
  clear.addEventListener("click", () => { empty(); input.focus(); });
  return empty;
}
const matches = (name, words) => words.every(word => slug(name).includes(word));
const wordsOf = text => slug(text).split("-").filter(Boolean);

/* Screen 2. */
const TONES = { strength: ["Strengths", "pos", "▲"], weakness: ["Weaknesses", "neg", "▼"], rule: ["Special rules", "", "•"] };
const AVOID_ITEMS = 3, LABEL_LENGTH = 32;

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
  $("effects").innerHTML = "<p><strong>" + escapeHtml(entry.character) + ".</strong> " + escapeHtml((EXPANSIONS[character.set] || "Base game") + ". " + character.unlockedBy) + ".</p>" +
    Object.entries(TONES).map(([tone, [title, color, sign]]) => {
      const effects = character.effects.filter((e, i) => character.tones[i] === tone);
      return effects.length ? '<p><strong class="' + color + '"><span aria-hidden="true">' + sign + "</span> " + title + ".</strong> " + effects.map(withTerms).join(" · ") + "</p>" : "";
    }).join("") + (character.tags.length ? "<p><strong>Item tags.</strong> " + escapeHtml(character.tags.join(", ")) + "</p>" : "");
  $("note").innerHTML = withTerms(entry.note);
  $("note").hidden = !entry.note;
}

/* Strength of a build at one wave, in percent of the best build of the character. */
function phaseBadge(phase) {
  const [color, sign, word] = phase.strength >= guide.meta.thresholds.strong ? ["pos", "▲", "Strong"] : phase.strength >= guide.meta.thresholds.average ? ["neu", "=", "Average"] : ["neg", "▼", "Weak"];
  return '<li class="state-' + color + '"><span class="muted">Wave ' + phase.at + '</span><strong><span aria-hidden="true">' + sign + "</span> " + phase.strength + '%<span class="visually-hidden">, ' + word + "</span></strong></li>";
}
/* Under the name of the build: its weapons, or the stat that protects it when it has no weapon. */
const buildHint = build => icons && build.weapons.length ? build.weapons.slice(0, 3).map(w => w.name).concat(build.change ? build.lateWeapons : []).map(name => icon("weapons", name, "small")).join("") :
  build.weapons.length ? "" : escapeHtml(build.name.split(" and ").pop());
/* The late weapon that replaces copies during the run, with the copies expected at each wave. */
const holdNote = build => !build.hold ? "" : '<p class="muted">Hold ' + build.hold.count + " weapons until wave " + build.hold.wave +
  ": each free slot gives " + build.hold.xp + "% XP Gain.</p>";
const changeNote = build => !build.change ? "" : '<p class="muted">Then replace copies with ' + term(build.lateWeapons[0], build.lateWeapons[0]) +
  " when the shop offers it: " + build.change.filter((c, i, all) => !i || c.count > all[i - 1].count).map(c => c.count + " by wave " + c.wave).join(", ") + ".</p>";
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
  const single = build.weapons.length === 1 && build.weapons[0].name === build.start && !build.lateWeapons.length;
  $("weapon-notes").innerHTML = (build.classes.length ? '<p class="muted">' + build.classes.map(c => c.count + " " + escapeHtml(c.name) + ": " + escapeHtml(c.bonus)).join(" · ") + "</p>" : "") +
    (build.start && !single ? '<p class="muted">Start with ' + term(build.start, build.start) + "." +
      (build.lateWeapons.length && !build.change ? " Later in the run: " + build.lateWeapons.map(w => term(w, w)).join(", ") + "." : "") + "</p>" : "") + holdNote(build) + changeNote(build);
  $("stats").innerHTML = build.upgrades.map(stat => statRow(stat, build.targets[stat])).join("");
  const last = build.phases[build.phases.length - 1].at;
  HELP.stats = "In order of priority, with the value to reach by wave " + last + ", then what an upgrade gives at tiers I to IV." +
    (build.avoidStats.length ? "</p><p>✕ Avoid: " + escapeHtml(build.avoidStats.join(", ")) + "." : "");
  $("note-weight").hidden = state.mode !== "endless";
  $("shop").innerHTML = shopTiers(build.shop);
  $("shop").querySelectorAll(".more").forEach(foldTier);
  for (const id of Object.keys(EXPANSIONS)) $("legend-" + id).hidden = !$("shop").querySelector(".badge." + id);
  $("avoid").innerHTML = itemsOf(avoidedBy(build)).slice(0, AVOID_ITEMS).map(item =>
    shopItem(item, { reason: "Avoid: " + avoidReason(item.name) }, tierBadge(item.tier))).join("");
  shownBuild = build;
  renderItemSearch();
  $("phases").innerHTML = build.phases.map(phaseBadge).join("");

  $("plan").innerHTML = build.phases.map(phase => "<li><h4>Waves " + escapeHtml(phase.waves) + ' <span class="muted">' + escapeHtml(phase.goal) + "</span></h4><dl>" +
    phase.steps.map(step => step.split(/: (.*)/)).map(([action, what]) => "<div><dt>" + escapeHtml(action) + "</dt><dd>" + withTerms(what) + "</dd></div>").join("") + "</dl></li>").join("");
  $("parameters").innerHTML = "<strong>Simulation.</strong> " + escapeHtml(MODES[state.mode].name + ", waves " + guide.meta.waves.join(", ") + ". Best gain first, " +
    build.upgradeCount + " tier II upgrades, items included. Game version " + guide.meta.gameVersion + ".");
  HELP.breakdown = "Estimated values at wave " + last + ". “Character” includes levels, waves and converted stats.";
  $("breakdown").innerHTML = build.stats.map(breakdownRow).join("");
  $("why").innerHTML = "<strong>Limits and figures.</strong> " + build.why.map(withTerms).join(" ");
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
  clearItemSearch();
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

const clearSearch = searchField($("search"), $("clear"), renderList, () => {
  const first = $("characters").querySelector("a");
  if (first) go(first.getAttribute("href"));
});
/* Enter closes the keyboard of a phone: the answer is already there. */
const clearItemSearch = searchField($("item-search"), $("item-clear"), () => { if (state.character) renderItemSearch(); }, () => $("item-search").blur());
document.addEventListener("keydown", event => {
  const field = !$("list-screen").hidden ? $("search") : !$("character-screen").hidden ? $("item-search") : null;
  if (event.key !== "/" || event.ctrlKey || event.metaKey || event.altKey || !field || event.target.closest("input")) return;
  event.preventDefault();
  field.focus();
});
$("reset").addEventListener("click", () => {
  clearSearch();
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
$("shop").addEventListener("click", event => {
  const button = event.target.closest(".more");
  if (!button) return;
  const tier = button.dataset.tier;
  if (!openTiers.delete(tier)) openTiers.add(tier);
  foldTier(button);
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
