// PantryPilot phone page: it talks to the Flask API and switches between the
// Scan, Pantry and Assistant tabs. All text from the server or the user goes
// onto the page with textContent, never innerHTML, so nobody can inject HTML.

// ---------------------------------------------------------------------------
// Settings
// ---------------------------------------------------------------------------

// The pantry API (SQLite) and the assistant API (Gemini) are switched on.
// Set a switch to true to use the sample data in sample_data.js instead.
const USE_SAMPLE_PANTRY = false;
const USE_SAMPLE_ASSISTANT = false;

// Phone photos are shrunk to this size before upload, so they send faster.
const MAX_PHOTO_SIZE = 1600;
const PHOTO_QUALITY = 0.85;

// How long to wait for the server before giving up (30 seconds).
const REQUEST_TIMEOUT_MS = 30000;

// Where the sample pantry is kept in this browser.
const SAMPLE_PANTRY_KEY = "pantrypilot.samplePantry";

// A date outside these years is almost always a typo, like 2207 instead of 2027.
const EARLIEST_YEAR = 2000;
const MOST_YEARS_AHEAD = 20;

// In the pantry, a date this many days away or less is "soon" and shows in bronze.
const SOON_DAYS = 3;

// A "made on" date is the day the food was made, so it can't be after today.
const MADE_ON_IN_FUTURE = "A made on date can't be in the future.";

// Near the question limit, the page shows how many characters are left.
const SHOW_COUNT_FROM = 50;

// The words the page shows for each label type.
const LABEL_NAMES = {
  expiration: "Use by / Expires",
  best_before: "Best before",
  sell_by: "Sell by",
  manufacturing: "Made on",
  other: "Other date",
};

// ---------------------------------------------------------------------------
// Small helpers
// ---------------------------------------------------------------------------

function $(id) {
  return document.getElementById(id);
}

// The error the page shows when the server can't be reached.
function makeNetworkError() {
  const error = new Error("We couldn't reach PantryPilot. Check your Wi-Fi and try again.");
  error.code = "network";
  return error;
}

// Send a request to the app's API and return its JSON answer.
// If something goes wrong, it throws an error with a sentence the user can read.
async function apiRequest(method, url, body) {
  const options = { method: method, headers: {} };
  if (body instanceof FormData) {
    options.body = body;
  } else if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }

  // If the server doesn't answer in time, the page stops waiting, so the user gets the
  // Wi-Fi message and a Try again button instead of a screen that never changes.
  const controller = new AbortController();
  options.signal = controller.signal;
  const timer = setTimeout(function () {
    controller.abort();
  }, REQUEST_TIMEOUT_MS);

  try {
    let response;
    try {
      response = await fetch(url, options);
    } catch (networkProblem) {
      throw makeNetworkError();
    }

    let data = {};
    try {
      data = await response.json();
    } catch (notJson) {
      // If the answer stopped halfway because of the time limit, it counts as a lost connection.
      if (controller.signal.aborted) {
        throw makeNetworkError();
      }
      // Some errors don't come back as JSON, so the plain sentence below is used instead.
    }

    if (!response.ok) {
      const error = new Error(data.error || "Something went wrong on our side. Please try again.");
      error.code = data.code || "server_error";
      throw error;
    }
    return data;
  } finally {
    // The answer came (or failed), so the timer isn't needed any more.
    clearTimeout(timer);
  }
}

// Show a short message at the bottom of the screen for 3 seconds.
let toastTimer = null;
function showToast(text) {
  const toast = $("toast");
  toast.textContent = text;
  toast.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(function () {
    toast.hidden = true;
  }, 3000);
}

// ---------------------------------------------------------------------------
// Tabs
// ---------------------------------------------------------------------------

const TAB_NAMES = ["home", "scan", "pantry", "assistant"];

// Show one tab's view, hide the others, and mark which tab is active.
function showTab(name) {
  for (const tabName of TAB_NAMES) {
    const isActive = tabName === name;
    $("view-" + tabName).hidden = !isActive;
    if (isActive) {
      $("tab-" + tabName).setAttribute("aria-current", "page");
    } else {
      $("tab-" + tabName).removeAttribute("aria-current");
    }
  }
  window.scrollTo(0, 0);

  // The pantry may have changed on another tab, so it is loaded fresh every time.
  if (name === "pantry") {
    refreshPantry();
  }
  if (name === "home") {
    refreshHome();
  }
}

// ---------------------------------------------------------------------------
// Dates
// ---------------------------------------------------------------------------

const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
const ONE_DAY = 24 * 60 * 60 * 1000;

// Turn "2027-01-05" into a Date at midnight on that day, in this phone's time zone.
// It is built from the three parts on purpose: new Date("2027-01-05") is read as
// UTC, and in the US that would show the day before.
function parseDate(text) {
  if (!text || !DATE_PATTERN.test(text)) {
    return null;
  }
  const parts = text.split("-");
  const year = Number(parts[0]);
  const month = Number(parts[1]);
  const day = Number(parts[2]);
  const date = new Date(year, month - 1, day);
  // A date like 2027-02-30 rolls over into March, so the check makes sure it stayed the same day.
  if (date.getFullYear() !== year || date.getMonth() !== month - 1 || date.getDate() !== day) {
    return null;
  }
  return date;
}

// "2027-01-05" becomes "Jan 5, 2027". A missing date becomes "No date".
function formatDate(text) {
  const date = parseDate(text);
  if (date === null) {
    return "No date";
  }
  return date.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

// How many days from today until the date. A negative number means it has passed.
function daysFromToday(text) {
  const date = parseDate(text);
  if (date === null) {
    return null;
  }
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  // Math.round also covers the days when the clocks change by one hour.
  return Math.round((date - today) / ONE_DAY);
}

// Turn a number of days into words, like "In 3 days" or "Yesterday".
function describeDays(days) {
  if (days === null) {
    return "";
  }
  if (days === 0) {
    return "Today";
  }
  if (days === 1) {
    return "Tomorrow";
  }
  if (days === -1) {
    return "Yesterday";
  }
  if (days > 1) {
    return "In " + days + " days";
  }
  return -days + " days ago";
}

// ---------------------------------------------------------------------------
// Item forms (the scan review form and the edit form use the same fields)
// ---------------------------------------------------------------------------

// An error that also says which field it is about, so the page can show it under that field.
function makeFieldError(fieldName, message) {
  const error = new Error(message);
  error.field = fieldName;
  return error;
}

// Read a product form and return a clean item.
// If something is missing or wrong, it throws an error with a sentence to show.
function readItemForm(form) {
  const productName = form.elements.productName.value.trim();
  const labelType = form.elements.labelType.value;
  const date = form.elements.date.value.trim();

  if (productName === "") {
    throw makeFieldError("productName", "Please add the product name.");
  }
  if (productName.length > 80) {
    throw makeFieldError("productName", "The product name can be at most 80 characters.");
  }
  // On a laptop, the date box can hold a half-typed date (like 01/05/yyyy). Its value
  // is then empty, so that is checked first, instead of saving "no date" by mistake.
  if (form.elements.date.validity.badInput) {
    throw makeFieldError("date", "Please finish the date, or clear it if the package has no date.");
  }
  if (date !== "" && parseDate(date) === null) {
    throw makeFieldError("date", "Date must look like 2027-01-05.");
  }
  if (date !== "") {
    const year = Number(date.slice(0, 4));
    if (year < EARLIEST_YEAR || year > new Date().getFullYear() + MOST_YEARS_AHEAD) {
      throw makeFieldError("date", "Please check the year.");
    }
    // A "made on" date is the day the food was made, so it can't be after today.
    if (labelType === "manufacturing" && daysFromToday(date) > 0) {
      throw makeFieldError("date", MADE_ON_IN_FUTURE);
    }
  }

  // An empty label or date means "unknown", which the pantry stores as null.
  let cleanLabel = labelType;
  if (cleanLabel === "") {
    cleanLabel = null;
  }
  let cleanDate = date;
  if (cleanDate === "") {
    cleanDate = null;
  }
  return { productName: productName, labelType: cleanLabel, date: cleanDate };
}

// Put an item's details into a product form.
function fillItemForm(form, item) {
  form.elements.productName.value = item.productName || "";
  form.elements.labelType.value = item.labelType || "";
  form.elements.date.value = item.date || "";
}

// Show an error sentence under a form.
function showFormError(elementId, message) {
  const box = $(elementId);
  box.textContent = message;
  box.hidden = false;
}

// Show an error sentence right under the field that needs fixing, give the
// field a red outline, and move the cursor there.
function showFieldError(form, fieldName, message) {
  clearFieldErrors(form);
  const input = form.elements[fieldName];
  const note = makeElement("p", "field-message", message);
  note.id = form.id + "-" + fieldName + "-error";
  // When the cursor is already in this field (Enter was pressed there), moving it
  // there again is not noticed, so the sentence is marked to be read out right away.
  if (document.activeElement === input) {
    note.setAttribute("role", "alert");
  }
  input.insertAdjacentElement("afterend", note);
  input.closest(".field").classList.add("field-invalid");
  // Screen readers read the sentence out when the field gets the focus.
  input.setAttribute("aria-invalid", "true");
  input.setAttribute("aria-describedby", note.id);
  input.focus();
}

// Take the error away from one field.
function clearFieldError(input) {
  const field = input.closest(".field");
  if (field === null) {
    return;
  }
  field.classList.remove("field-invalid");
  const note = field.querySelector(".field-message");
  if (note !== null) {
    note.remove();
  }
  input.removeAttribute("aria-invalid");
  input.removeAttribute("aria-describedby");
}

// Take the errors away from every field of a form.
function clearFieldErrors(form) {
  for (const input of form.querySelectorAll("input, select")) {
    clearFieldError(input);
  }
}

// Show a problem from readItemForm: under its field if it has one, otherwise under the form.
function showItemProblem(form, errorId, problem) {
  if (problem.field) {
    showFieldError(form, problem.field, problem.message);
  } else {
    showFormError(errorId, problem.message);
  }
}

// ---------------------------------------------------------------------------
// Pantry storage: the sample list in this browser, or the pantry API
// ---------------------------------------------------------------------------

const ITEM_FIELDS = ["productName", "labelType", "date"];

// If the browser blocks storage (for example in private browsing), the list
// is kept in memory instead, so the page still works until it is closed.
let memoryPantry = null;
let storageBlocked = false;

// Make a separate copy of a list of items, so changing one never changes the other.
function copyItems(items) {
  return JSON.parse(JSON.stringify(items));
}

function readSampleItems() {
  let saved = null;
  try {
    saved = localStorage.getItem(SAMPLE_PANTRY_KEY);
  } catch (problem) {
    storageBlocked = true;
  }
  if (saved !== null) {
    try {
      return JSON.parse(saved);
    } catch (brokenData) {
      // The saved list is broken, so the page starts again from the sample items below.
    }
  }
  if (memoryPantry === null) {
    memoryPantry = copyItems(SAMPLE_PANTRY);
  }
  return memoryPantry;
}

function writeSampleItems(items) {
  memoryPantry = items;
  try {
    localStorage.setItem(SAMPLE_PANTRY_KEY, JSON.stringify(items));
  } catch (problem) {
    storageBlocked = true;
  }
}

// Get every pantry item.
async function loadPantry() {
  if (USE_SAMPLE_PANTRY) {
    return copyItems(readSampleItems());
  }
  return await apiRequest("GET", "/pantry/items");
}

// Save a new item and return it with the id it was given.
async function addPantryItem(item) {
  if (USE_SAMPLE_PANTRY) {
    const items = readSampleItems();
    // A new item gets the next id after the highest one, like a database would give.
    let nextId = 1;
    for (const existing of items) {
      if (existing.id >= nextId) {
        nextId = existing.id + 1;
      }
    }
    const saved = { id: nextId, productName: item.productName, labelType: item.labelType, date: item.date };
    items.push(saved);
    writeSampleItems(items);
    return copyItems(saved);
  }
  return await apiRequest("POST", "/pantry/items", item);
}

// Change some fields of one item and return the updated item.
async function updatePantryItem(id, changes) {
  if (USE_SAMPLE_PANTRY) {
    const items = readSampleItems();
    for (const item of items) {
      if (item.id === id) {
        // Only the fields that were sent change, the same way PATCH works.
        for (const field of ITEM_FIELDS) {
          if (field in changes) {
            item[field] = changes[field];
          }
        }
        writeSampleItems(items);
        return copyItems(item);
      }
    }
    const error = new Error("That item isn't in your pantry anymore.");
    error.code = "not_found";
    throw error;
  }
  return await apiRequest("PATCH", "/pantry/items/" + id, changes);
}

// Remove one item from the pantry.
async function deletePantryItem(id) {
  if (USE_SAMPLE_PANTRY) {
    const kept = [];
    for (const item of readSampleItems()) {
      if (item.id !== id) {
        kept.push(item);
      }
    }
    writeSampleItems(kept);
    return;
  }
  await apiRequest("DELETE", "/pantry/items/" + id);
}

// ---------------------------------------------------------------------------
// Scan tab
// ---------------------------------------------------------------------------

let currentPhoto = null;   // the shrunk photo, kept so Try again can send it again
let previewUrl = null;     // the address of the preview picture in this browser
let scanBusy = false;      // true while a photo is being read, so a second tap does nothing
let saveBusy = false;      // true while an item is being saved, for the same reason

// The page passes ?sample=... from its own address on to the scan, so testers
// can see the other example results, for example /?sample=ambiguous.
function sampleQuery() {
  const sample = new URLSearchParams(window.location.search).get("sample");
  if (sample) {
    return "?sample=" + encodeURIComponent(sample);
  }
  return "";
}

// Show one step of the Scan tab: "start", "preview" or "review".
function showScanStep(step) {
  $("scan-start").hidden = step !== "start";
  $("scan-preview").hidden = step !== "preview";
  $("review-form").hidden = step !== "review";
  $("scan-error").hidden = true;
}

// Make a phone photo smaller before sending it. Big photos are slow to send,
// and drawing the photo onto a canvas also turns iPhone HEIC photos into JPEG.
function shrinkPhoto(file) {
  return new Promise(function (resolve) {
    const fileUrl = URL.createObjectURL(file);
    const picture = new Image();

    picture.onload = function () {
      let width = picture.naturalWidth;
      let height = picture.naturalHeight;
      const longestSide = Math.max(width, height);
      if (longestSide > MAX_PHOTO_SIZE) {
        const scale = MAX_PHOTO_SIZE / longestSide;
        width = Math.round(width * scale);
        height = Math.round(height * scale);
      }
      const canvas = document.createElement("canvas");
      canvas.width = width;
      canvas.height = height;
      canvas.getContext("2d").drawImage(picture, 0, 0, width, height);
      URL.revokeObjectURL(fileUrl);
      canvas.toBlob(function (blob) {
        // If the browser can't make a JPEG, the original file is sent instead.
        resolve(blob || file);
      }, "image/jpeg", PHOTO_QUALITY);
    };

    picture.onerror = function () {
      // This browser can't open the photo (for example HEIC on some laptops),
      // so the original file is sent and the server answers.
      URL.revokeObjectURL(fileUrl);
      resolve(file);
    };

    picture.src = fileUrl;
  });
}

// Show the chosen photo, so the user can check it before reading the date.
async function choosePhoto(file) {
  if (!file) {
    return;
  }
  currentPhoto = await shrinkPhoto(file);
  if (previewUrl !== null) {
    URL.revokeObjectURL(previewUrl);
  }
  previewUrl = URL.createObjectURL(currentPhoto);
  $("preview-image").src = previewUrl;
  showScanStep("preview");
  // The buttons the user just used are now hidden, so the focus moves to the next step.
  $("read-date").focus();
}

// Send the photo to the server and show what it read.
async function readDate() {
  // A second tap while the first one is still working does nothing.
  if (scanBusy || currentPhoto === null) {
    return;
  }
  scanBusy = true;
  $("scan-error").hidden = true;
  $("preview-actions").hidden = true;
  $("scan-loading").hidden = false;
  $("photo-frame").classList.add("is-reading");

  let result = null;
  let problem = null;
  try {
    const form = new FormData();
    form.append("image", currentPhoto, "photo.jpg");
    result = await apiRequest("POST", "/scans" + sampleQuery(), form);
  } catch (error) {
    problem = error;
  }

  // The waiting is over, so the buttons come back first.
  scanBusy = false;
  $("scan-loading").hidden = true;
  $("preview-actions").hidden = false;
  $("photo-frame").classList.remove("is-reading");

  if (problem !== null) {
    $("scan-error-text").textContent = problem.message;
    $("scan-error").hidden = false;
    // On a small screen the message can end up below the tab bar, so it is scrolled into view.
    $("scan-error").scrollIntoView({ block: "nearest" });
    return;
  }
  showReview(result);
}

// Fill the review form with what the server read, so the user can check it.
function showReview(result) {
  const rawText = result.rawText || "";
  const form = $("review-form");
  form.reset();
  clearFieldErrors(form);
  fillItemForm(form, { productName: "", labelType: result.labelType, date: result.date });
  $("review-title").textContent = "Review details";

  // The photo stays in view, so the person can check the text against it.
  if (previewUrl !== null) {
    $("review-photo").src = previewUrl;
    $("review-photo").hidden = false;
  } else {
    $("review-photo").hidden = true;
  }

  $("raw-text").textContent = rawText;
  // When nothing was read, there is nothing to show in the "We read" box.
  $("raw-text-box").hidden = rawText === "";

  const notice = $("review-notice");
  if (result.requiresReview) {
    if (rawText === "") {
      notice.textContent = "We couldn't read the date. Retake the photo or enter it manually.";
    } else {
      notice.textContent = "Please review these details before saving.";
    }
    notice.hidden = false;
  } else {
    notice.hidden = true;
  }

  $("review-error").hidden = true;
  $("review-retake").textContent = "Retake";
  showScanStep("review");
  // The focus moves to the new step, so a screen reader reads it out.
  $("review-title").focus();
}

// Let the user type the details in, without a photo.
function startManualEntry() {
  const form = $("review-form");
  form.reset();
  clearFieldErrors(form);
  fillItemForm(form, { productName: "", labelType: null, date: null });
  $("review-title").textContent = "Enter details";
  // There is no photo when the details are typed in.
  $("review-photo").hidden = true;
  $("raw-text-box").hidden = true;
  $("review-notice").hidden = true;
  $("review-error").hidden = true;
  // No photo was taken, so the button that goes back says Cancel, not Retake.
  $("review-retake").textContent = "Cancel";
  showScanStep("review");
  $("review-title").focus();
}

// Save the checked item to the pantry.
async function saveScannedItem(event) {
  event.preventDefault();
  if (saveBusy) {
    return;
  }

  // Each try starts clean, so only the newest problem is shown.
  clearFieldErrors($("review-form"));
  $("review-error").hidden = true;

  let item;
  try {
    item = readItemForm($("review-form"));
  } catch (problem) {
    showItemProblem($("review-form"), "review-error", problem);
    return;
  }

  saveBusy = true;
  $("save-item").disabled = true;
  try {
    const saved = await addPantryItem(item);
    showToast("Saved " + saved.productName + " to your pantry.");
    resetScan();
    // The form is gone, so the focus goes back to the first button of the Scan tab.
    $("take-photo-button").focus();
  } catch (error) {
    showFormError("review-error", error.message);
  } finally {
    saveBusy = false;
    $("save-item").disabled = false;
  }
}

// Go back to the start of the Scan tab.
function resetScan() {
  currentPhoto = null;
  // Clearing the inputs lets the user pick the same photo again if they want.
  $("photo-take").value = "";
  $("photo-choose").value = "";
  $("review-form").reset();
  showScanStep("start");
}

// ---------------------------------------------------------------------------
// VAE examples on the Scan tab
// ---------------------------------------------------------------------------

let vaeBusy = false;   // true while the VAE is making pictures, so a second tap does nothing

// Ask the server for 8 new date pictures from the VAE and show them.
async function loadVaeSamples() {
  if (vaeBusy) {
    return;
  }
  vaeBusy = true;
  const button = $("vae-more");
  button.disabled = true;
  button.textContent = "Loading…";

  let result = null;
  let problem = null;
  try {
    result = await apiRequest("GET", "/vae/samples");
  } catch (error) {
    problem = error;
  }

  // The waiting is over, so the button comes back first.
  vaeBusy = false;
  button.disabled = false;
  button.textContent = "Show more";

  // The examples are extra, so if they can't be made, the card just goes away.
  if (problem !== null) {
    $("vae-card").hidden = true;
    return;
  }
  showVaeSamples(result.samples);
}

// Put the new pictures in the card in place of the old ones, and show the card.
function showVaeSamples(samples) {
  const box = $("vae-pictures");
  box.textContent = "";
  for (const sample of samples) {
    const picture = document.createElement("img");
    picture.src = sample;
    picture.alt = "Example of a printed date";
    box.appendChild(picture);
  }
  $("vae-card").hidden = false;
}

// ---------------------------------------------------------------------------
// Home tab
// ---------------------------------------------------------------------------

// How many items show under "Soonest dates".
const HOME_ITEMS = 3;

// One of these shows under "Label tip", a different one on each visit.
const LABEL_TIPS = [
  "Best before is about quality, not safety.",
  "Use by is the last day the maker says to use the food.",
  "Sell by tells the store how long to keep the product on the shelf.",
  "A made on date is the day the food was made, not when it runs out.",
];

// "Good morning", "Good afternoon" or "Good evening", from the phone's clock.
function greeting() {
  const hour = new Date().getHours();
  if (hour < 12) {
    return "Good morning";
  }
  if (hour < 18) {
    return "Good afternoon";
  }
  return "Good evening";
}

// Draw the Home tab from the pantry list.
function renderHome(items) {
  $("home-title").textContent = greeting();

  // Step 1: Count the items that need using soon or are past their date,
  // with the same rules as the Pantry tab (made on dates don't count).
  let past = 0;
  let soon = 0;
  const dated = [];
  for (const item of sortItems(items)) {
    const days = daysFromToday(item.date);
    if (days === null || !countsAsDue(item)) {
      continue;
    }
    dated.push(item);
    if (days < 0) {
      past = past + 1;
    } else if (days <= SOON_DAYS) {
      soon = soon + 1;
    }
  }

  const counts = $("home-counts");
  counts.textContent = "";
  if (items.length > 0) {
    if (soon === 1) {
      counts.appendChild(makeElement("p", "home-count", "1 item needs using soon."));
    } else if (soon > 1) {
      counts.appendChild(makeElement("p", "home-count", soon + " items need using soon."));
    }
    if (past === 1) {
      counts.appendChild(makeElement("p", "home-count home-count-past", "1 item is past its date."));
    } else if (past > 1) {
      counts.appendChild(makeElement("p", "home-count home-count-past", past + " items are past their date."));
    }
    if (soon === 0 && past === 0) {
      counts.appendChild(makeElement("p", "home-count", "Nothing needs using soon."));
    }
  }

  // Step 2: Show the items with the soonest dates.
  const list = $("home-list");
  list.textContent = "";
  for (const item of dated.slice(0, HOME_ITEMS)) {
    const row = makeElement("li", "home-row", "");
    row.appendChild(makeElement("span", "home-name", item.productName));
    const days = daysFromToday(item.date);
    const when = makeElement("span", "item-when", describeDays(days));
    if (days < 0) {
      when.classList.add("is-past");
    } else if (days <= SOON_DAYS) {
      when.classList.add("is-soon");
    }
    row.appendChild(when);
    list.appendChild(row);
  }
  $("home-empty").hidden = items.length > 0;
  $("home-see-all").hidden = items.length === 0;

  // Step 3: A label tip, picked at random.
  $("home-tip-text").textContent = LABEL_TIPS[Math.floor(Math.random() * LABEL_TIPS.length)];
}

// Load the pantry and draw the Home tab, or show what went wrong.
async function refreshHome() {
  $("home-error").hidden = true;
  try {
    const items = await loadPantry();
    renderHome(items);
  } catch (error) {
    $("home-title").textContent = greeting();
    $("home-error-text").textContent = error.message;
    $("home-error").hidden = false;
  }
}

// ---------------------------------------------------------------------------
// Pantry tab
// ---------------------------------------------------------------------------

let editingId = null;   // the id of the item open in the edit dialog
let editBusy = false;   // true while an edit is being saved

// Sort by date, soonest first. Items without a date go last, and items with
// the same date are sorted by name.
function sortItems(items) {
  const sorted = items.slice();
  sorted.sort(function (first, second) {
    if (first.date === second.date) {
      return first.productName.localeCompare(second.productName, "en", { sensitivity: "base" });
    }
    if (first.date === null) {
      return 1;
    }
    if (second.date === null) {
      return -1;
    }
    // Dates written as YYYY-MM-DD sort correctly as plain text.
    if (first.date < second.date) {
      return -1;
    }
    return 1;
  });
  return sorted;
}

// Make a small page element with a class and some text.
// Only textContent is used, so a name like "<b>Oats</b>" shows as plain text.
function makeElement(tag, className, text) {
  const element = document.createElement(tag);
  element.className = className;
  element.textContent = text;
  return element;
}

// A "made on" date says when the food was made, not when to use it, so it is
// never shown as passed or soon, and the summary doesn't count it.
function countsAsDue(item) {
  return item.labelType !== "manufacturing";
}

// Build one row of the pantry list.
function makeItemRow(item) {
  const row = makeElement("li", "item", "");

  // Left side: the product name and its label badge.
  const about = makeElement("div", "item-about", "");
  about.appendChild(makeElement("p", "item-name", item.productName));
  if (item.labelType && LABEL_NAMES[item.labelType]) {
    about.appendChild(makeElement("span", "badge badge-" + item.labelType, LABEL_NAMES[item.labelType]));
  } else {
    about.appendChild(makeElement("span", "badge badge-none", "No label type"));
  }

  // Right side: the printed date, and how far away it is.
  const when = makeElement("div", "item-date", "");
  if (parseDate(item.date) === null) {
    when.appendChild(makeElement("span", "no-date", "No date"));
  } else {
    when.appendChild(makeElement("span", "stamp", formatDate(item.date)));
  }
  const days = daysFromToday(item.date);
  const whenText = makeElement("span", "item-when", describeDays(days));
  // A passed date shows in red and a date in the next few days in bronze, so they stand out.
  if (days !== null && countsAsDue(item)) {
    if (days < 0) {
      whenText.classList.add("is-past");
    } else if (days <= SOON_DAYS) {
      whenText.classList.add("is-soon");
    }
  }
  when.appendChild(whenText);

  // Bottom: Edit and Delete as small pencil and trash icons. The longer names
  // help people who use a screen reader, and the title shows when the mouse is over it.
  const actions = makeElement("div", "item-actions", "");
  const editButton = makeElement("button", "edit-button", "");
  editButton.appendChild($("icon-edit").content.cloneNode(true));
  editButton.title = "Edit";
  editButton.type = "button";
  editButton.setAttribute("aria-label", "Edit " + item.productName);
  editButton.addEventListener("click", function () {
    openEditDialog(item);
  });
  const deleteButton = makeElement("button", "delete-button", "");
  deleteButton.appendChild($("icon-delete").content.cloneNode(true));
  deleteButton.title = "Delete";
  deleteButton.type = "button";
  deleteButton.setAttribute("aria-label", "Delete " + item.productName);
  deleteButton.addEventListener("click", function () {
    confirmDelete(item);
  });
  actions.appendChild(editButton);
  actions.appendChild(deleteButton);

  row.appendChild(about);
  row.appendChild(when);
  row.appendChild(actions);
  return row;
}

// Count the items whose date has passed or is coming soon, and show that above the list.
function renderSummary(items) {
  let past = 0;
  let soon = 0;
  for (const item of items) {
    const days = daysFromToday(item.date);
    if (days === null || !countsAsDue(item)) {
      continue;
    }
    if (days < 0) {
      past = past + 1;
    } else if (days <= SOON_DAYS) {
      soon = soon + 1;
    }
  }

  const summary = $("pantry-summary");
  summary.textContent = "";
  if (past === 1) {
    summary.appendChild(makeElement("span", "summary-past", "1 item is past its date"));
  } else if (past > 1) {
    summary.appendChild(makeElement("span", "summary-past", past + " items are past their date"));
  }
  if (soon === 1) {
    summary.appendChild(makeElement("span", "summary-soon", "1 item is due in the next " + SOON_DAYS + " days"));
  } else if (soon > 1) {
    summary.appendChild(makeElement("span", "summary-soon", soon + " items are due in the next " + SOON_DAYS + " days"));
  }
  // With nothing to warn about, there is no summary, so the page stays calm.
  summary.hidden = past === 0 && soon === 0;
}

// Draw the whole pantry list.
function renderPantry(items) {
  const list = $("pantry-list");
  list.textContent = "";
  for (const item of sortItems(items)) {
    list.appendChild(makeItemRow(item));
  }
  $("pantry-empty").hidden = items.length > 0;
  // If the browser blocks storage, a notice warns that the list won't be kept.
  $("storage-notice").hidden = !(USE_SAMPLE_PANTRY && storageBlocked);
  renderSummary(items);
}

// Load the pantry again and draw it, or show what went wrong.
async function refreshPantry() {
  $("pantry-error").hidden = true;
  try {
    const items = await loadPantry();
    renderPantry(items);
  } catch (error) {
    $("pantry-error-text").textContent = error.message;
    $("pantry-error").hidden = false;
  }
}

// After the list is drawn again, put the focus back on one item's Edit button,
// so a keyboard user doesn't lose their place. If it isn't there, use the heading.
function focusEditButton(productName) {
  for (const button of document.querySelectorAll("#pantry-list .edit-button")) {
    if (button.getAttribute("aria-label") === "Edit " + productName) {
      button.focus();
      return;
    }
  }
  $("pantry-title").focus();
}

// Open the edit dialog with one item's details in it.
function openEditDialog(item) {
  editingId = item.id;
  clearFieldErrors($("edit-form"));
  fillItemForm($("edit-form"), item);
  $("edit-error").hidden = true;
  $("edit-dialog").showModal();
}

// Save the changes from the edit dialog.
async function saveEditedItem(event) {
  event.preventDefault();
  if (editBusy) {
    return;
  }

  // Each try starts clean, so only the newest problem is shown.
  clearFieldErrors($("edit-form"));
  $("edit-error").hidden = true;

  let changes;
  try {
    changes = readItemForm($("edit-form"));
  } catch (problem) {
    showItemProblem($("edit-form"), "edit-error", problem);
    return;
  }

  editBusy = true;
  try {
    await updatePantryItem(editingId, changes);
    $("edit-dialog").close();
    showToast("Saved changes to " + changes.productName + ".");
    await refreshPantry();
    focusEditButton(changes.productName);
  } catch (error) {
    showFormError("edit-error", error.message);
  } finally {
    editBusy = false;
  }
}

// Delete one item, after the user says yes.
async function confirmDelete(item) {
  // The browser asks first, so one wrong tap can't delete anything.
  if (!window.confirm("Delete " + item.productName + " from your pantry?")) {
    return;
  }
  try {
    await deletePantryItem(item.id);
    showToast("Deleted " + item.productName + ".");
    await refreshPantry();
    // The row is gone, so the focus goes to the pantry heading.
    $("pantry-title").focus();
  } catch (error) {
    $("pantry-error-text").textContent = error.message;
    $("pantry-error").hidden = false;
  }
}

// ---------------------------------------------------------------------------
// Assistant tab
// ---------------------------------------------------------------------------

// How the sample assistant says each label in a sentence.
const LABEL_PHRASES = {
  expiration: "use by",
  best_before: "best before",
  sell_by: "sell by",
  manufacturing: "made on",
};

let askBusy = false;          // true while a question is being answered
let offlineTriesLeft = 0;     // only for /?assistant=offline, to test the error and Try again

// Find the words in a piece of text, in lower case: "My oats?" gives ["my", "oats"].
function wordsIn(text) {
  return text.toLowerCase().match(/[a-z]+/g) || [];
}

// The sample assistant's answer about one pantry item.
function answerAboutItem(item) {
  if (parseDate(item.date) === null) {
    return "Your " + item.productName + " was saved without a date, so I don't know it. You can add it from the Pantry tab.";
  }
  const phrase = LABEL_PHRASES[item.labelType];
  if (phrase) {
    return "The label on your " + item.productName + " says " + phrase + " " + formatDate(item.date) + ".";
  }
  return "The label on your " + item.productName + " shows " + formatDate(item.date) + ".";
}

// The sample assistant: it answers from the pantry list and the sample answers.
function sampleAnswer(question, items) {
  const questionWords = wordsIn(question);

  // Step 1: if the question names something in the pantry (any word of 3 or
  // more letters from its name, like "oats"), the answer is about that item.
  for (const item of items) {
    for (const word of wordsIn(item.productName)) {
      if (word.length >= 3 && questionWords.includes(word)) {
        return answerAboutItem(item);
      }
    }
  }

  // Step 2: otherwise, a label word in the question gets explained.
  const lowerQuestion = question.toLowerCase();
  if (lowerQuestion.includes("best before")) {
    return SAMPLE_ANSWERS.best_before;
  }
  if (lowerQuestion.includes("use by") || lowerQuestion.includes("expire") || lowerQuestion.includes("expiration")) {
    return SAMPLE_ANSWERS.expiration;
  }
  if (lowerQuestion.includes("sell by")) {
    return SAMPLE_ANSWERS.sell_by;
  }
  if (lowerQuestion.includes("made on") || lowerQuestion.includes("manufactur") || lowerQuestion.includes("mfg")) {
    return SAMPLE_ANSWERS.manufacturing;
  }
  return SAMPLE_ANSWERS.fallback;
}

// Get an answer from the sample assistant, or from the assistant API.
async function askAssistant(question) {
  if (USE_SAMPLE_ASSISTANT) {
    if (offlineTriesLeft > 0) {
      offlineTriesLeft = offlineTriesLeft - 1;
      const error = new Error("The assistant isn't available right now.");
      error.code = "try_again";
      throw error;
    }
    const items = await loadPantry();
    return sampleAnswer(question, items);
  }
  // The pantry list goes with the question, so the assistant can answer about
  // saved items wherever the pantry is kept (on this phone, or in the pantry API).
  const items = await loadPantry();
  const data = await apiRequest("POST", "/assistant", { question: question, items: items });
  return data.answer;
}

// Add a chat bubble. role is "user" or "assistant".
function addBubble(role, text) {
  const bubble = makeElement("p", "bubble bubble-" + role, text);
  $("chat").appendChild(bubble);
  bubble.scrollIntoView({ block: "nearest" });
  return bubble;
}

// Add a "thinking" bubble with three bouncing dots. Screen readers hear "Thinking…".
function addThinkingBubble() {
  const bubble = addBubble("assistant", "");
  bubble.classList.add("bubble-thinking");
  bubble.appendChild(makeElement("span", "visually-hidden", "Thinking…"));
  const dots = makeElement("span", "dots", "");
  dots.setAttribute("aria-hidden", "true");
  for (let i = 0; i < 3; i++) {
    dots.appendChild(makeElement("i", "", ""));
  }
  bubble.appendChild(dots);
  return bubble;
}

// Add a bubble that says what went wrong, with a Try again button.
function addErrorBubble(message, question) {
  const bubble = makeElement("div", "bubble bubble-error", "");
  bubble.appendChild(makeElement("span", "", message));
  const retry = makeElement("button", "", "Try again");
  retry.type = "button";
  retry.addEventListener("click", function () {
    bubble.remove();
    sendQuestion(question, true);
  });
  bubble.appendChild(retry);
  $("chat").appendChild(bubble);
  bubble.scrollIntoView({ block: "nearest" });
}

// The Ask button only works when there is a question and nothing else is running.
function updateSendButton() {
  $("ask-send").disabled = askBusy || $("question").value.trim() === "";
}

// Ask one question and show the answer. On Try again, isRetry is true,
// so the question is not shown a second time.
async function sendQuestion(question, isRetry) {
  const cleanQuestion = question.trim();
  if (askBusy || cleanQuestion === "") {
    return;
  }
  askBusy = true;
  updateSendButton();
  if (!isRetry) {
    addBubble("user", cleanQuestion);
  }
  const thinking = addThinkingBubble();

  try {
    const answer = await askAssistant(cleanQuestion);
    thinking.remove();
    addBubble("assistant", answer);
  } catch (error) {
    thinking.remove();
    addErrorBubble(error.message, cleanQuestion);
  } finally {
    askBusy = false;
    updateSendButton();
  }
}

// Send what the user typed in the question box.
function submitQuestion(event) {
  event.preventDefault();
  const question = $("question").value;
  if (askBusy || question.trim() === "") {
    return;
  }
  $("question").value = "";
  updateQuestionCount();
  sendQuestion(question, false);
}

// Show how many characters are left, but only near the limit, so the box stays clean.
// The limit comes from the box itself (maxlength="300" in index.html). The count is a
// polite live region, so screen readers read it out too; it is empty away from the limit.
function updateQuestionCount() {
  const box = $("question");
  const left = box.maxLength - box.value.length;
  const count = $("question-count");
  if (left === 1) {
    count.textContent = "1 character left";
  } else if (left <= SHOW_COUNT_FROM) {
    count.textContent = left + " characters left";
  } else {
    count.textContent = "";
  }
}

// ---------------------------------------------------------------------------
// Start the page
// ---------------------------------------------------------------------------

function setUpPage() {
  for (const tabName of TAB_NAMES) {
    $("tab-" + tabName).addEventListener("click", function () {
      showTab(tabName);
    });
  }

  // Scan tab: the two buttons open the hidden photo inputs.
  $("take-photo-button").addEventListener("click", function () {
    $("photo-take").click();
  });
  $("choose-photo-button").addEventListener("click", function () {
    $("photo-choose").click();
  });
  $("photo-take").addEventListener("change", function (event) {
    choosePhoto(event.target.files[0]);
  });
  $("photo-choose").addEventListener("change", function (event) {
    choosePhoto(event.target.files[0]);
  });
  $("manual-entry").addEventListener("click", startManualEntry);
  $("read-date").addEventListener("click", readDate);
  $("scan-retry").addEventListener("click", readDate);
  $("retake").addEventListener("click", resetScan);
  $("review-retake").addEventListener("click", resetScan);
  $("review-form").addEventListener("submit", saveScannedItem);
  $("vae-more").addEventListener("click", loadVaeSamples);

  // Pantry tab
  $("edit-form").addEventListener("submit", saveEditedItem);
  // A field's error goes away as soon as the user starts fixing it.
  for (const formId of ["review-form", "edit-form"]) {
    $(formId).addEventListener("input", function (event) {
      clearFieldError(event.target);
      // If the label was the mistake behind "a made on date can't be in the future",
      // a new label takes that date error away. Other date errors stay until the date is fixed.
      if (event.target.name === "labelType") {
        const dateNote = $(formId + "-date-error");
        if (dateNote !== null && dateNote.textContent === MADE_ON_IN_FUTURE) {
          clearFieldError($(formId).elements.date);
        }
      }
    });
    // Clearing a half-typed date leaves the box's value empty, as it already was,
    // so no "input" event comes. Once the box is fully empty, its error goes away.
    $(formId).elements.date.addEventListener("keyup", function (event) {
      const box = event.target;
      if (box.value === "" && !box.validity.badInput) {
        clearFieldError(box);
      }
    });
  }
  $("edit-cancel").addEventListener("click", function () {
    $("edit-dialog").close();
  });
  $("go-scan").addEventListener("click", function () {
    showTab("scan");
  });
  $("pantry-retry").addEventListener("click", refreshPantry);

  // Assistant tab
  $("ask-form").addEventListener("submit", submitQuestion);
  $("question").addEventListener("input", updateSendButton);
  $("question").addEventListener("input", updateQuestionCount);
  for (const chip of document.querySelectorAll("#suggestions .chip")) {
    chip.addEventListener("click", function () {
      sendQuestion(chip.textContent, false);
    });
  }
  // /?assistant=offline makes the first question fail, so testers can see
  // the error and Try again before the real assistant is connected.
  if (new URLSearchParams(window.location.search).get("assistant") === "offline") {
    offlineTriesLeft = 1;
  }

  // The badges show while a switch is on: the pantry is saved on this phone,
  // and the assistant gives sample answers instead of using the real API.
  $("sample-badge-pantry").hidden = !USE_SAMPLE_PANTRY;
  $("sample-badge-assistant").hidden = !USE_SAMPLE_ASSISTANT;

  // Home tab
  // "Scan a package" opens the camera right away (a file picker on a laptop). The photo
  // then shows on the Scan tab. It must happen in the same tap, or the phone won't open it.
  $("home-scan").addEventListener("click", function () {
    showTab("scan");
    $("photo-take").click();
  });
  $("home-ask").addEventListener("click", function () {
    showTab("assistant");
  });
  $("home-see-all").addEventListener("click", function () {
    showTab("pantry");
  });

  showTab("home");

  // The VAE examples load in the background, so the page doesn't wait for them.
  loadVaeSamples();
}

setUpPage();
