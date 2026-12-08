// app.js - the code for the PantryPilot phone page (Home, Scan, Pantry and Assistant tabs).
//
// What we do in this file:
//   Step 1: Settings - the switches and numbers the page use.
//   Step 2: Small helpers - get a page part by id, talk to the server, show a short message.
//   Step 3: Tabs - show one tab and hide the others.
//   Step 4: Dates - read a date, write it nice, count days left.
//   Step 5: Item forms - read and check the product form, show errors under the fields.
//   Step 6: Pantry storage - get, add, change and delete items (sample list or pantry API).
//   Step 7: Scan tab - shrink the photo, send it to server, show what it read, save it.
//   Step 8: VAE examples - ask server for example date pictures and show them on Scan tab.
//   Step 9: Home tab - greeting, how many items need using soon, soonest items, a label tip.
//   Step 10: Pantry tab - draw the list, the summary, edit and delete items.
//   Step 11: Assistant tab - send a question, show the answer in chat bubbles.
//   Step 12: Start the page - connect all buttons to the functions and open Home tab.
//
// Note: all text from server or user go on the page with textContent, never innerHTML,
// so nobody can sneak HTML into the page.

// ---------------------------------------------------------------------------
// Step 1: Settings
// ---------------------------------------------------------------------------

// Here we pick real pantry API (SQLite) and real assistant API (Gemini).
// Make a switch true if we want the sample data from sample_data.js instead.
const USE_SAMPLE_PANTRY = false;
const USE_SAMPLE_ASSISTANT = false;

// We make phone photos this small before upload, so they send faster.
const MAX_PHOTO_SIZE = 1600;
const PHOTO_QUALITY = 0.85;

// How long we wait for server before we give up (30 seconds).
const REQUEST_TIMEOUT_MS = 30000;

// The name we use to keep the sample pantry in this browser.
const SAMPLE_PANTRY_KEY = "pantrypilot.samplePantry";

// A year outside this range is almost always a typo, like 2207 instead of 2027.
const EARLIEST_YEAR = 2000;
const MOST_YEARS_AHEAD = 20;

// In pantry, a date this many days away or less is "soon" and we show it in bronze.
const SOON_DAYS = 3;

// A "made on" date is the day food was made, so it can't be after today.
const MADE_ON_IN_FUTURE = "A made on date can't be in the future.";

// When question is near the limit, we show how many characters are left.
const SHOW_COUNT_FROM = 50;

// The words we show on the page for each label type.
const LABEL_NAMES = {
  expiration: "Use by / Expires",
  best_before: "Best before",
  sell_by: "Sell by",
  manufacturing: "Made on",
  other: "Other date",
};

// ---------------------------------------------------------------------------
// Step 2: Small helpers
// ---------------------------------------------------------------------------

// 2.1: short way to get a page part by its id ($).
function $(id) {
  return document.getElementById(id);
}

// 2.2: here we make the error we show when the server can't be reached (makeNetworkError).
function makeNetworkError() {
  const error = new Error("We couldn't reach PantryPilot. Check your Wi-Fi and try again.");
  error.code = "network";
  return error;
}

// 2.3: here we send a request to our API and give back its JSON answer (apiRequest).
// If something go wrong, we throw an error with a sentence the user can read.
async function apiRequest(method, url, body) {
  // 2.3.1: make the request options. A photo goes as FormData, other things as JSON.
  const options = { method: method, headers: {} };
  if (body instanceof FormData) {
    options.body = body;
  } else if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }

  // 2.3.2: start a timer. If server don't answer in time we stop waiting, so user get
  // the Wi-Fi message and a Try again button, not a screen that never change.
  const controller = new AbortController();
  options.signal = controller.signal;
  const timer = setTimeout(function () {
    controller.abort();
  }, REQUEST_TIMEOUT_MS);

  try {
    // 2.3.3: send the request. If it can't even go out, we say it's a network problem.
    let response;
    try {
      response = await fetch(url, options);
    } catch (networkProblem) {
      throw makeNetworkError();
    }

    // 2.3.4: read the answer as JSON.
    let data = {};
    try {
      data = await response.json();
    } catch (notJson) {
      // If the answer stop halfway because of time limit, we count it as lost connection.
      if (controller.signal.aborted) {
        throw makeNetworkError();
      }
      // Some errors don't come back as JSON, so we use the plain sentence below.
    }

    // 2.3.5: if server say error, throw it with server's sentence (or our plain one).
    if (!response.ok) {
      const error = new Error(data.error || "Something went wrong on our side. Please try again.");
      error.code = data.code || "server_error";
      throw error;
    }
    return data;
  } finally {
    // 2.3.6: answer came (or failed), so we stop the timer.
    clearTimeout(timer);
  }
}

// 2.4: here we show a short message at bottom of screen for 3 seconds (showToast).
let toastTimer = null;
function showToast(text) {
  // 2.4.1: put the text in the message box and show it.
  const toast = $("toast");
  toast.textContent = text;
  toast.hidden = false;
  // 2.4.2: stop the old timer and start a new one that hide it after 3 seconds.
  clearTimeout(toastTimer);
  toastTimer = setTimeout(function () {
    toast.hidden = true;
  }, 3000);
}

// ---------------------------------------------------------------------------
// Step 3: Tabs
// ---------------------------------------------------------------------------

const TAB_NAMES = ["home", "scan", "pantry", "assistant"];

// 3.1: here we show one tab, hide the others, and mark which tab is active (showTab).
function showTab(name) {
  // 3.1.1: go through all tabs, show the picked one and hide the rest.
  for (const tabName of TAB_NAMES) {
    const isActive = tabName === name;
    $("view-" + tabName).hidden = !isActive;
    if (isActive) {
      $("tab-" + tabName).setAttribute("aria-current", "page");
    } else {
      $("tab-" + tabName).removeAttribute("aria-current");
    }
  }
  // 3.1.2: go back to top of the page.
  window.scrollTo(0, 0);

  // 3.1.3: pantry maybe changed on another tab, so we load it fresh every time.
  if (name === "pantry") {
    refreshPantry();
  }
  if (name === "home") {
    refreshHome();
  }
}

// ---------------------------------------------------------------------------
// Step 4: Dates
// ---------------------------------------------------------------------------

const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
const ONE_DAY = 24 * 60 * 60 * 1000;

// 4.1: here we turn "2027-01-05" into a Date at midnight that day, in phone's time zone (parseDate).
// We build it from the three parts on purpose: new Date("2027-01-05") is read as
// UTC, and in the US that show the day before.
function parseDate(text) {
  // 4.1.1: if text is empty or not like 2027-01-05, there is no date.
  if (!text || !DATE_PATTERN.test(text)) {
    return null;
  }
  // 4.1.2: split into year, month, day and make the Date.
  const parts = text.split("-");
  const year = Number(parts[0]);
  const month = Number(parts[1]);
  const day = Number(parts[2]);
  const date = new Date(year, month - 1, day);
  // 4.1.3: a date like 2027-02-30 roll over into March, so we check it stayed same day.
  if (date.getFullYear() !== year || date.getMonth() !== month - 1 || date.getDate() !== day) {
    return null;
  }
  return date;
}

// 4.2: here "2027-01-05" become "Jan 5, 2027". A missing date become "No date" (formatDate).
function formatDate(text) {
  const date = parseDate(text);
  if (date === null) {
    return "No date";
  }
  return date.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

// 4.3: here we count days from today until the date (daysFromToday).
// Negative number mean it already passed.
function daysFromToday(text) {
  // 4.3.1: read the date. No date, no count.
  const date = parseDate(text);
  if (date === null) {
    return null;
  }
  // 4.3.2: get today at midnight and count the days between.
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  // Math.round also cover the days when clocks change by one hour.
  return Math.round((date - today) / ONE_DAY);
}

// 4.4: here we turn a number of days into words, like "In 3 days" or "Yesterday" (describeDays).
function describeDays(days) {
  // 4.4.1: no days, no words.
  if (days === null) {
    return "";
  }
  // 4.4.2: the special words for today, tomorrow and yesterday.
  if (days === 0) {
    return "Today";
  }
  if (days === 1) {
    return "Tomorrow";
  }
  if (days === -1) {
    return "Yesterday";
  }
  // 4.4.3: otherwise "In X days" for future, "X days ago" for past.
  if (days > 1) {
    return "In " + days + " days";
  }
  return -days + " days ago";
}

// ---------------------------------------------------------------------------
// Step 5: Item forms (scan review form and edit form use the same fields)
// ---------------------------------------------------------------------------

// 5.1: here we make an error that also say which field it is about (makeFieldError),
// so we show it under that field.
function makeFieldError(fieldName, message) {
  const error = new Error(message);
  error.field = fieldName;
  return error;
}

// Here we read a product form and give back a clean item.
// 5.2: here we read a product form and give back a clean item (readItemForm).
function readItemForm(form) {
  // 5.2.1: take the values out of the form.
  const productName = form.elements.productName.value.trim();
  const labelType = form.elements.labelType.value;
  const date = form.elements.date.value.trim();

  // 5.2.2: check the product name.
  if (productName === "") {
    throw makeFieldError("productName", "Please add the product name.");
  }
  if (productName.length > 80) {
    throw makeFieldError("productName", "The product name can be at most 80 characters.");
  }
  // 5.2.3: check the date. On a laptop the date box can hold half-typed date (like 01/05/yyyy).
  // Then its value is empty, so we check this first, not save "no date" by mistake.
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
    // A "made on" date is the day food was made, so it can't be after today.
    if (labelType === "manufacturing" && daysFromToday(date) > 0) {
      throw makeFieldError("date", MADE_ON_IN_FUTURE);
    }
  }

  // 5.2.4: empty label or date mean "unknown", and pantry keep that as null.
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

// 5.3: here we put an item's details into a product form (fillItemForm).
function fillItemForm(form, item) {
  form.elements.productName.value = item.productName || "";
  form.elements.labelType.value = item.labelType || "";
  form.elements.date.value = item.date || "";
}

// 5.4: here we show an error sentence under a form (showFormError).
function showFormError(elementId, message) {
  const box = $(elementId);
  box.textContent = message;
  box.hidden = false;
}

// 5.5: here we show error sentence right under the field to fix (showFieldError),
// give the field a red outline, and move the cursor there.
function showFieldError(form, fieldName, message) {
  // 5.5.1: clear old errors and make the new sentence.
  clearFieldErrors(form);
  const input = form.elements[fieldName];
  const note = makeElement("p", "field-message", message);
  note.id = form.id + "-" + fieldName + "-error";
  // 5.5.2: if cursor is already in this field (Enter pressed there), moving it there
  // again is not noticed, so we mark the sentence to be read out right away.
  if (document.activeElement === input) {
    note.setAttribute("role", "alert");
  }
  // 5.5.3: put the sentence under the field and make field red.
  input.insertAdjacentElement("afterend", note);
  input.closest(".field").classList.add("field-invalid");
  // 5.5.4: screen readers read the sentence when field get the focus, then we move cursor there.
  input.setAttribute("aria-invalid", "true");
  input.setAttribute("aria-describedby", note.id);
  input.focus();
}

// 5.6: here we take the error away from one field (clearFieldError).
function clearFieldError(input) {
  // 5.6.1: find the field box. If none, nothing to do.
  const field = input.closest(".field");
  if (field === null) {
    return;
  }
  // 5.6.2: remove red outline and the error sentence.
  field.classList.remove("field-invalid");
  const note = field.querySelector(".field-message");
  if (note !== null) {
    note.remove();
  }
  // 5.6.3: remove the screen reader marks too.
  input.removeAttribute("aria-invalid");
  input.removeAttribute("aria-describedby");
}

// 5.7: here we take the errors away from every field of a form (clearFieldErrors).
function clearFieldErrors(form) {
  for (const input of form.querySelectorAll("input, select")) {
    clearFieldError(input);
  }
}

// 5.8: here we show a problem from readItemForm (showItemProblem):
// under its field if it has one, else under the form.
function showItemProblem(form, errorId, problem) {
  if (problem.field) {
    showFieldError(form, problem.field, problem.message);
  } else {
    showFormError(errorId, problem.message);
  }
}

// ---------------------------------------------------------------------------
// Step 6: Pantry storage - sample list in this browser, or the pantry API
// ---------------------------------------------------------------------------

const ITEM_FIELDS = ["productName", "labelType", "date"];

// If browser block storage (like in private browsing), we keep the list in
// memory instead, so the page still work until it is closed.
let memoryPantry = null;
let storageBlocked = false;

// 6.1: here we make a separate copy of a list of items (copyItems),
// so changing one never change the other.
function copyItems(items) {
  return JSON.parse(JSON.stringify(items));
}

// 6.2: here we get the sample pantry list kept in this browser (readSampleItems).
function readSampleItems() {
  // 6.2.1: try to read the saved list. If browser block it, we remember that.
  let saved = null;
  try {
    saved = localStorage.getItem(SAMPLE_PANTRY_KEY);
  } catch (problem) {
    storageBlocked = true;
  }
  // 6.2.2: if we found a saved list, turn it back into items.
  if (saved !== null) {
    try {
      return JSON.parse(saved);
    } catch (brokenData) {
      // The saved list is broken, so we start again from the sample items below.
    }
  }
  // 6.2.3: no saved list, so we use the list in memory (made from the sample items).
  if (memoryPantry === null) {
    memoryPantry = copyItems(SAMPLE_PANTRY);
  }
  return memoryPantry;
}

// 6.3: here we save the sample pantry list, in memory and in this browser (writeSampleItems).
function writeSampleItems(items) {
  memoryPantry = items;
  try {
    localStorage.setItem(SAMPLE_PANTRY_KEY, JSON.stringify(items));
  } catch (problem) {
    storageBlocked = true;
  }
}

// 6.4: here we get every pantry item (loadPantry).
async function loadPantry() {
  if (USE_SAMPLE_PANTRY) {
    return copyItems(readSampleItems());
  }
  return await apiRequest("GET", "/pantry/items");
}

// 6.5: here we save a new item and give it back with the id it got (addPantryItem).
async function addPantryItem(item) {
  // 6.5.1: sample mode - we add it to the list in this browser.
  if (USE_SAMPLE_PANTRY) {
    const items = readSampleItems();
    // New item get next id after the highest one, like a database would give.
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
  // 6.5.2: normal mode - we send it to the pantry API.
  return await apiRequest("POST", "/pantry/items", item);
}

// 6.6: here we change some fields of one item and give back the updated item (updatePantryItem).
async function updatePantryItem(id, changes) {
  // 6.6.1: sample mode - find the item in the browser list and change it.
  if (USE_SAMPLE_PANTRY) {
    const items = readSampleItems();
    for (const item of items) {
      if (item.id === id) {
        // Only the fields that were sent change, same way PATCH works.
        for (const field of ITEM_FIELDS) {
          if (field in changes) {
            item[field] = changes[field];
          }
        }
        writeSampleItems(items);
        return copyItems(item);
      }
    }
    // 6.6.2: item not found, so we throw a "not found" error.
    const error = new Error("That item isn't in your pantry anymore.");
    error.code = "not_found";
    throw error;
  }
  // 6.6.3: normal mode - we send the changes to the pantry API.
  return await apiRequest("PATCH", "/pantry/items/" + id, changes);
}

// 6.7: here we remove one item from the pantry (deletePantryItem).
async function deletePantryItem(id) {
  // 6.7.1: sample mode - keep every item except this one, and save.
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
  // 6.7.2: normal mode - we ask the pantry API to delete it.
  await apiRequest("DELETE", "/pantry/items/" + id);
}

// ---------------------------------------------------------------------------
// Step 7: Scan tab
// ---------------------------------------------------------------------------

let currentPhoto = null;   // the shrunk photo, we keep it so Try again can send it again
let previewUrl = null;     // the address of the preview picture in this browser
let scanBusy = false;      // true while photo is being read, so a second tap do nothing
let saveBusy = false;      // true while item is being saved, same reason

// 7.1: here we pass ?sample=... from the page address on to the scan (sampleQuery),
// so testers can see the other example results, for example /?sample=ambiguous.
function sampleQuery() {
  const sample = new URLSearchParams(window.location.search).get("sample");
  if (sample) {
    return "?sample=" + encodeURIComponent(sample);
  }
  return "";
}

// 7.2: here we show one part of the Scan tab: "start", "preview" or "review" (showScanStep).
function showScanStep(step) {
  $("scan-start").hidden = step !== "start";
  $("scan-preview").hidden = step !== "preview";
  $("review-form").hidden = step !== "review";
  $("scan-error").hidden = true;
}

// 7.3: here we make a phone photo smaller before sending (shrinkPhoto). Big photos are slow
// to send, and drawing the photo on a canvas also turn iPhone HEIC photos into JPEG.
function shrinkPhoto(file) {
  return new Promise(function (resolve) {
    // 7.3.1: load the photo file into a picture.
    const fileUrl = URL.createObjectURL(file);
    const picture = new Image();

    picture.onload = function () {
      // 7.3.2: if the longest side is too big, we scale both sides down.
      let width = picture.naturalWidth;
      let height = picture.naturalHeight;
      const longestSide = Math.max(width, height);
      if (longestSide > MAX_PHOTO_SIZE) {
        const scale = MAX_PHOTO_SIZE / longestSide;
        width = Math.round(width * scale);
        height = Math.round(height * scale);
      }
      // 7.3.3: draw it on a canvas at the new size.
      const canvas = document.createElement("canvas");
      canvas.width = width;
      canvas.height = height;
      canvas.getContext("2d").drawImage(picture, 0, 0, width, height);
      URL.revokeObjectURL(fileUrl);
      // 7.3.4: turn the canvas into a JPEG and give it back.
      canvas.toBlob(function (blob) {
        // If browser can't make a JPEG, we send the original file instead.
        resolve(blob || file);
      }, "image/jpeg", PHOTO_QUALITY);
    };

    picture.onerror = function () {
      // This browser can't open the photo (like HEIC on some laptops),
      // so we send the original file and let the server answer.
      URL.revokeObjectURL(fileUrl);
      resolve(file);
    };

    picture.src = fileUrl;
  });
}

// 7.4: here we show the picked photo, so user can check it before we read the date (choosePhoto).
async function choosePhoto(file) {
  // 7.4.1: no file picked, nothing to do.
  if (!file) {
    return;
  }
  // 7.4.2: shrink the photo and keep it.
  currentPhoto = await shrinkPhoto(file);
  // 7.4.3: throw away old preview address and show the new photo.
  if (previewUrl !== null) {
    URL.revokeObjectURL(previewUrl);
  }
  previewUrl = URL.createObjectURL(currentPhoto);
  $("preview-image").src = previewUrl;
  showScanStep("preview");
  // 7.4.4: buttons user just used are hidden now, so focus move to next step.
  $("read-date").focus();
}

// 7.5: here we send the photo to server and show what it read (readDate).
async function readDate() {
  // 7.5.1: a second tap while first one still working do nothing.
  if (scanBusy || currentPhoto === null) {
    return;
  }
  // 7.5.2: show the loading look and hide the buttons.
  scanBusy = true;
  $("scan-error").hidden = true;
  $("preview-actions").hidden = true;
  $("scan-loading").hidden = false;
  $("photo-frame").classList.add("is-reading");

  // 7.5.3: send photo to server.
  let result = null;
  let problem = null;
  try {
    const form = new FormData();
    form.append("image", currentPhoto, "photo.jpg");
    result = await apiRequest("POST", "/scans" + sampleQuery(), form);
  } catch (error) {
    problem = error;
  }

  // 7.5.4: waiting is over, so buttons come back first.
  scanBusy = false;
  $("scan-loading").hidden = true;
  $("preview-actions").hidden = false;
  $("photo-frame").classList.remove("is-reading");

  // 7.5.5: if server say error, show it on screen.
  if (problem !== null) {
    $("scan-error-text").textContent = problem.message;
    $("scan-error").hidden = false;
    // On small screen the message can end up below tab bar, so we scroll it into view.
    $("scan-error").scrollIntoView({ block: "nearest" });
    return;
  }
  // 7.5.6: all good, show the review form.
  showReview(result);
}

// 7.6: here we fill the review form with what server read, so user can check it (showReview).
function showReview(result) {
  // 7.6.1: clear the form and put in the label and date server found.
  const rawText = result.rawText || "";
  const form = $("review-form");
  form.reset();
  clearFieldErrors(form);
  fillItemForm(form, { productName: "", labelType: result.labelType, date: result.date });
  $("review-title").textContent = "Review details";

  // 7.6.2: photo stay in view, so the person can check the text against it.
  if (previewUrl !== null) {
    $("review-photo").src = previewUrl;
    $("review-photo").hidden = false;
  } else {
    $("review-photo").hidden = true;
  }

  // 7.6.3: show the text we read. When nothing was read, we hide the "We read" box.
  $("raw-text").textContent = rawText;
  $("raw-text-box").hidden = rawText === "";

  // 7.6.4: if server say it need a check, show a notice (different one if nothing was read).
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

  // 7.6.5: show the review step. Focus move there, so a screen reader read it out.
  $("review-error").hidden = true;
  $("review-retake").textContent = "Retake";
  showScanStep("review");
  $("review-title").focus();
}

// 7.7: here we let the user type the details in, without a photo (startManualEntry).
function startManualEntry() {
  // 7.7.1: clear the form, no label and no date.
  const form = $("review-form");
  form.reset();
  clearFieldErrors(form);
  fillItemForm(form, { productName: "", labelType: null, date: null });
  $("review-title").textContent = "Enter details";
  // 7.7.2: there is no photo when details are typed, so we hide photo, read text and notices.
  $("review-photo").hidden = true;
  $("raw-text-box").hidden = true;
  $("review-notice").hidden = true;
  $("review-error").hidden = true;
  // 7.7.3: no photo was taken, so the go back button say Cancel, not Retake.
  $("review-retake").textContent = "Cancel";
  // 7.7.4: show the form and move focus to its title.
  showScanStep("review");
  $("review-title").focus();
}

// 7.8: here we save the checked item to the pantry (saveScannedItem).
async function saveScannedItem(event) {
  // 7.8.1: stop the browser from sending the form, and skip if already saving.
  event.preventDefault();
  if (saveBusy) {
    return;
  }

  // 7.8.2: each try start clean, so only the newest problem is shown.
  clearFieldErrors($("review-form"));
  $("review-error").hidden = true;

  // 7.8.3: read and check the form. If something wrong, show it and stop.
  let item;
  try {
    item = readItemForm($("review-form"));
  } catch (problem) {
    showItemProblem($("review-form"), "review-error", problem);
    return;
  }

  // 7.8.4: save the item, show a message and go back to start of Scan tab.
  saveBusy = true;
  $("save-item").disabled = true;
  try {
    const saved = await addPantryItem(item);
    showToast("Saved " + saved.productName + " to your pantry.");
    resetScan();
    // Form is gone, so focus go back to first button of Scan tab.
    $("take-photo-button").focus();
  } catch (error) {
    // 7.8.5: if save failed, show the error under the form.
    showFormError("review-error", error.message);
  } finally {
    // 7.8.6: saving is done, so Save button work again.
    saveBusy = false;
    $("save-item").disabled = false;
  }
}

// 7.9: here we go back to the start of the Scan tab (resetScan).
function resetScan() {
  currentPhoto = null;
  // We clear the inputs so the user can pick the same photo again if they want.
  $("photo-take").value = "";
  $("photo-choose").value = "";
  $("review-form").reset();
  showScanStep("start");
}

// ---------------------------------------------------------------------------
// Step 8: VAE examples on the Scan tab
// ---------------------------------------------------------------------------

let vaeBusy = false;   // true while VAE is making pictures, so a second tap do nothing

// 8.1: here we ask server for 8 new date pictures from the VAE and show them (loadVaeSamples).
async function loadVaeSamples() {
  // 8.1.1: if already loading, do nothing. Else turn button into "Loading…".
  if (vaeBusy) {
    return;
  }
  vaeBusy = true;
  const button = $("vae-more");
  button.disabled = true;
  button.textContent = "Loading…";

  // 8.1.2: ask server for the pictures.
  let result = null;
  let problem = null;
  try {
    result = await apiRequest("GET", "/vae/samples");
  } catch (error) {
    problem = error;
  }

  // 8.1.3: waiting is over, so button come back first.
  vaeBusy = false;
  button.disabled = false;
  button.textContent = "Show more";

  // 8.1.4: examples are extra, so if they can't be made, the card just go away.
  if (problem !== null) {
    $("vae-card").hidden = true;
    return;
  }
  // 8.1.5: show the new pictures.
  showVaeSamples(result.samples);
}

// 8.2: here we put new pictures in the card instead of the old ones (showVaeSamples),
// and show the card.
function showVaeSamples(samples) {
  // 8.2.1: empty the box.
  const box = $("vae-pictures");
  box.textContent = "";
  // 8.2.2: add one picture for each sample.
  for (const sample of samples) {
    const picture = document.createElement("img");
    picture.src = sample;
    picture.alt = "Example of a printed date";
    box.appendChild(picture);
  }
  // 8.2.3: show the card.
  $("vae-card").hidden = false;
}

// ---------------------------------------------------------------------------
// Step 9: Home tab
// ---------------------------------------------------------------------------

// How many items we show under "Soonest dates".
const HOME_ITEMS = 3;

// We show one of these under "Label tip", a different one on each visit.
const LABEL_TIPS = [
  "Best before is about quality, not safety.",
  "Use by is the last day the maker says to use the food.",
  "Sell by tells the store how long to keep the product on the shelf.",
  "A made on date is the day the food was made, not when it runs out.",
];

// 9.1: here we say "Good morning", "Good afternoon" or "Good evening", from phone's clock (greeting).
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

// 9.2: here we draw the Home tab from the pantry list (renderHome).
function renderHome(items) {
  $("home-title").textContent = greeting();

  // 9.2.1: count items that need using soon or are past their date,
  // same rules as Pantry tab (made on dates don't count).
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

  // 9.2.2: write the counts as sentences (only if pantry is not empty).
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

  // 9.2.3: here we show the items soonest first (only the first few).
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
  // 9.2.4: empty pantry show the empty note, full pantry show "See all".
  $("home-empty").hidden = items.length > 0;
  $("home-see-all").hidden = items.length === 0;

  // 9.2.5: a label tip, picked at random.
  $("home-tip-text").textContent = LABEL_TIPS[Math.floor(Math.random() * LABEL_TIPS.length)];
}

// 9.3: here we load the pantry and draw Home tab, or show what went wrong (refreshHome).
async function refreshHome() {
  // 9.3.1: hide old error.
  $("home-error").hidden = true;
  try {
    // 9.3.2: load pantry and draw Home.
    const items = await loadPantry();
    renderHome(items);
  } catch (error) {
    // 9.3.3: if loading failed, still show greeting, plus the error.
    $("home-title").textContent = greeting();
    $("home-error-text").textContent = error.message;
    $("home-error").hidden = false;
  }
}

// ---------------------------------------------------------------------------
// Step 10: Pantry tab
// ---------------------------------------------------------------------------

let editingId = null;   // the id of the item open in edit dialog
let editBusy = false;   // true while an edit is being saved

// 10.1: here we sort by date, soonest first (sortItems). Items with no date go last,
// and items with the same date are sorted by name.
function sortItems(items) {
  // 10.1.1: make a copy, so we don't change the original list.
  const sorted = items.slice();
  // 10.1.2: sort the copy with our rules.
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
    // Dates written as YYYY-MM-DD sort right as plain text.
    if (first.date < second.date) {
      return -1;
    }
    return 1;
  });
  return sorted;
}

// 10.2: here we make a small page element with a class and some text (makeElement).
// We only use textContent, so a name like "<b>Oats</b>" show as plain text.
function makeElement(tag, className, text) {
  const element = document.createElement(tag);
  element.className = className;
  element.textContent = text;
  return element;
}

// 10.3: a "made on" date say when food was made, not when to use it (countsAsDue),
// so we never show it as passed or soon, and the summary don't count it.
function countsAsDue(item) {
  return item.labelType !== "manufacturing";
}

// 10.4: here we build one row of the pantry list (makeItemRow).
function makeItemRow(item) {
  const row = makeElement("li", "item", "");

  // 10.4.1: left side - the product name and its label badge.
  const about = makeElement("div", "item-about", "");
  about.appendChild(makeElement("p", "item-name", item.productName));
  if (item.labelType && LABEL_NAMES[item.labelType]) {
    about.appendChild(makeElement("span", "badge badge-" + item.labelType, LABEL_NAMES[item.labelType]));
  } else {
    about.appendChild(makeElement("span", "badge badge-none", "No label type"));
  }

  // 10.4.2: right side - the printed date, and how far away it is.
  const when = makeElement("div", "item-date", "");
  if (parseDate(item.date) === null) {
    when.appendChild(makeElement("span", "no-date", "No date"));
  } else {
    when.appendChild(makeElement("span", "stamp", formatDate(item.date)));
  }
  const days = daysFromToday(item.date);
  const whenText = makeElement("span", "item-when", describeDays(days));
  // Passed date show in red and date in next few days in bronze, so they stand out.
  if (days !== null && countsAsDue(item)) {
    if (days < 0) {
      whenText.classList.add("is-past");
    } else if (days <= SOON_DAYS) {
      whenText.classList.add("is-soon");
    }
  }
  when.appendChild(whenText);

  // 10.4.3: bottom - Edit and Delete as small pencil and trash icons. The longer names
  // help people who use a screen reader, and the title show when mouse is over it.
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

  // 10.4.4: put the three parts in the row.
  row.appendChild(about);
  row.appendChild(when);
  row.appendChild(actions);
  return row;
}

// 10.5: here we count items whose date passed or is coming soon (renderSummary),
// and show that above the list.
function renderSummary(items) {
  // 10.5.1: count past and soon items (made on dates don't count).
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

  // 10.5.2: write the counts as short lines.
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
  // 10.5.3: nothing to warn about, so we hide the summary and page stay calm.
  summary.hidden = past === 0 && soon === 0;
}

// 10.6: here we draw the whole pantry list (renderPantry).
function renderPantry(items) {
  // 10.6.1: empty the list and add one row per item, soonest first.
  const list = $("pantry-list");
  list.textContent = "";
  for (const item of sortItems(items)) {
    list.appendChild(makeItemRow(item));
  }
  // 10.6.2: show the empty note if there are no items.
  $("pantry-empty").hidden = items.length > 0;
  // 10.6.3: if browser block storage, a notice warn that the list won't be kept.
  $("storage-notice").hidden = !(USE_SAMPLE_PANTRY && storageBlocked);
  // 10.6.4: draw the summary above the list.
  renderSummary(items);
}

// 10.7: here we load the pantry again and draw it, or show what went wrong (refreshPantry).
async function refreshPantry() {
  // 10.7.1: hide old error.
  $("pantry-error").hidden = true;
  try {
    // 10.7.2: load pantry and draw it.
    const items = await loadPantry();
    renderPantry(items);
  } catch (error) {
    // 10.7.3: if loading failed, show the error.
    $("pantry-error-text").textContent = error.message;
    $("pantry-error").hidden = false;
  }
}

// 10.8: after list is drawn again, we put focus back on one item's Edit button (focusEditButton),
// so keyboard user don't lose their place. If it isn't there, we use the heading.
function focusEditButton(productName) {
  // 10.8.1: go through Edit buttons and focus the one for this product.
  for (const button of document.querySelectorAll("#pantry-list .edit-button")) {
    if (button.getAttribute("aria-label") === "Edit " + productName) {
      button.focus();
      return;
    }
  }
  // 10.8.2: not found, so focus the pantry heading.
  $("pantry-title").focus();
}

// 10.9: here we open the edit dialog with one item's details in it (openEditDialog).
function openEditDialog(item) {
  // 10.9.1: remember which item, clear old errors and fill the form.
  editingId = item.id;
  clearFieldErrors($("edit-form"));
  fillItemForm($("edit-form"), item);
  // 10.9.2: hide old error and open the dialog.
  $("edit-error").hidden = true;
  $("edit-dialog").showModal();
}

// 10.10: here we save the changes from the edit dialog (saveEditedItem).
async function saveEditedItem(event) {
  // 10.10.1: stop browser from sending the form, and skip if already saving.
  event.preventDefault();
  if (editBusy) {
    return;
  }

  // 10.10.2: each try start clean, so only the newest problem is shown.
  clearFieldErrors($("edit-form"));
  $("edit-error").hidden = true;

  // 10.10.3: read and check the form. If something wrong, show it and stop.
  let changes;
  try {
    changes = readItemForm($("edit-form"));
  } catch (problem) {
    showItemProblem($("edit-form"), "edit-error", problem);
    return;
  }

  // 10.10.4: save the changes, close dialog, show message, draw list again, focus the item.
  editBusy = true;
  try {
    await updatePantryItem(editingId, changes);
    $("edit-dialog").close();
    showToast("Saved changes to " + changes.productName + ".");
    await refreshPantry();
    focusEditButton(changes.productName);
  } catch (error) {
    // 10.10.5: if save failed, show the error in the dialog.
    showFormError("edit-error", error.message);
  } finally {
    editBusy = false;
  }
}

// 10.11: here we delete one item, after the user say yes (confirmDelete).
async function confirmDelete(item) {
  // 10.11.1: browser ask first, so one wrong tap can't delete anything.
  if (!window.confirm("Delete " + item.productName + " from your pantry?")) {
    return;
  }
  try {
    // 10.11.2: delete it, show a message and draw the list again.
    await deletePantryItem(item.id);
    showToast("Deleted " + item.productName + ".");
    await refreshPantry();
    // Row is gone, so focus go to the pantry heading.
    $("pantry-title").focus();
  } catch (error) {
    // 10.11.3: if delete failed, show the error.
    $("pantry-error-text").textContent = error.message;
    $("pantry-error").hidden = false;
  }
}

// ---------------------------------------------------------------------------
// Step 11: Assistant tab
// ---------------------------------------------------------------------------

// How the sample assistant say each label in a sentence.
const LABEL_PHRASES = {
  expiration: "use by",
  best_before: "best before",
  sell_by: "sell by",
  manufacturing: "made on",
};

let askBusy = false;          // true while a question is being answered
let offlineTriesLeft = 0;     // only for /?assistant=offline, to test the error and Try again

// 11.1: here we find the words in a text, in lower case: "My oats?" give ["my", "oats"] (wordsIn).
function wordsIn(text) {
  return text.toLowerCase().match(/[a-z]+/g) || [];
}

// 11.2: here the sample assistant make its answer about one pantry item (answerAboutItem).
function answerAboutItem(item) {
  // 11.2.1: item has no date, so we say we don't know it.
  if (parseDate(item.date) === null) {
    return "Your " + item.productName + " was saved without a date, so I don't know it. You can add it from the Pantry tab.";
  }
  // 11.2.2: say the label and the date (or just the date if label is unknown).
  const phrase = LABEL_PHRASES[item.labelType];
  if (phrase) {
    return "The label on your " + item.productName + " says " + phrase + " " + formatDate(item.date) + ".";
  }
  return "The label on your " + item.productName + " shows " + formatDate(item.date) + ".";
}

// 11.3: the sample assistant: it answer from the pantry list and the sample answers (sampleAnswer).
function sampleAnswer(question, items) {
  const questionWords = wordsIn(question);

  // 11.3.1: if question name something in pantry (any word of 3 or more
  // letters from its name, like "oats"), the answer is about that item.
  for (const item of items) {
    for (const word of wordsIn(item.productName)) {
      if (word.length >= 3 && questionWords.includes(word)) {
        return answerAboutItem(item);
      }
    }
  }

  // 11.3.2: otherwise, if question has a label word, we explain that label.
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
  // 11.3.3: nothing matched, so we give the backup answer.
  return SAMPLE_ANSWERS.fallback;
}

// 11.4: here we get an answer from the sample assistant, or from the assistant API (askAssistant).
async function askAssistant(question) {
  // 11.4.1: sample mode. In offline test, first tries fail on purpose, else sample answer.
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
  // 11.4.2: real mode. Pantry list go with the question, so assistant can answer about
  // saved items wherever the pantry is kept (on this phone, or in the pantry API).
  const items = await loadPantry();
  const data = await apiRequest("POST", "/assistant", { question: question, items: items });
  return data.answer;
}

// 11.5: here we add a chat bubble. role is "user" or "assistant" (addBubble).
function addBubble(role, text) {
  const bubble = makeElement("p", "bubble bubble-" + role, text);
  $("chat").appendChild(bubble);
  bubble.scrollIntoView({ block: "nearest" });
  return bubble;
}

// 11.6: here we add a "thinking" bubble with three bouncing dots (addThinkingBubble).
// Screen readers hear "Thinking…".
function addThinkingBubble() {
  // 11.6.1: make an empty assistant bubble with hidden "Thinking…" text.
  const bubble = addBubble("assistant", "");
  bubble.classList.add("bubble-thinking");
  bubble.appendChild(makeElement("span", "visually-hidden", "Thinking…"));
  // 11.6.2: add the three dots (screen readers skip them).
  const dots = makeElement("span", "dots", "");
  dots.setAttribute("aria-hidden", "true");
  for (let i = 0; i < 3; i++) {
    dots.appendChild(makeElement("i", "", ""));
  }
  bubble.appendChild(dots);
  return bubble;
}

// 11.7: here we add a bubble that say what went wrong, with a Try again button (addErrorBubble).
function addErrorBubble(message, question) {
  // 11.7.1: make the bubble with the error sentence.
  const bubble = makeElement("div", "bubble bubble-error", "");
  bubble.appendChild(makeElement("span", "", message));
  // 11.7.2: Try again button remove this bubble and send same question again.
  const retry = makeElement("button", "", "Try again");
  retry.type = "button";
  retry.addEventListener("click", function () {
    bubble.remove();
    sendQuestion(question, true);
  });
  // 11.7.3: add bubble to chat and scroll to it.
  bubble.appendChild(retry);
  $("chat").appendChild(bubble);
  bubble.scrollIntoView({ block: "nearest" });
}

// 11.8: Ask button only work when there is a question and nothing else is running (updateSendButton).
function updateSendButton() {
  $("ask-send").disabled = askBusy || $("question").value.trim() === "";
}

// 11.9: here we ask one question and show the answer (sendQuestion). On Try again, isRetry
// is true, so we don't show the question a second time.
async function sendQuestion(question, isRetry) {
  // 11.9.1: skip if busy or question is empty.
  const cleanQuestion = question.trim();
  if (askBusy || cleanQuestion === "") {
    return;
  }
  // 11.9.2: lock Ask button, show user's bubble (not on retry) and the thinking bubble.
  askBusy = true;
  updateSendButton();
  if (!isRetry) {
    addBubble("user", cleanQuestion);
  }
  const thinking = addThinkingBubble();

  try {
    // 11.9.3: get the answer and swap thinking bubble for the answer.
    const answer = await askAssistant(cleanQuestion);
    thinking.remove();
    addBubble("assistant", answer);
  } catch (error) {
    // 11.9.4: if it failed, swap thinking bubble for an error bubble.
    thinking.remove();
    addErrorBubble(error.message, cleanQuestion);
  } finally {
    // 11.9.5: done, so Ask button can work again.
    askBusy = false;
    updateSendButton();
  }
}

// 11.10: here we send what the user typed in the question box (submitQuestion).
function submitQuestion(event) {
  // 11.10.1: stop browser from sending the form, skip if busy or empty.
  event.preventDefault();
  const question = $("question").value;
  if (askBusy || question.trim() === "") {
    return;
  }
  // 11.10.2: empty the box, update the count, and send the question.
  $("question").value = "";
  updateQuestionCount();
  sendQuestion(question, false);
}

// 11.11: here we show how many characters are left (updateQuestionCount), but only near
// the limit, so box stay clean.
// The limit come from the box itself (maxlength="300" in index.html). The count is a
// polite live region, so screen readers read it too; it is empty away from the limit.
function updateQuestionCount() {
  // 11.11.1: count characters left.
  const box = $("question");
  const left = box.maxLength - box.value.length;
  // 11.11.2: write the count, or nothing if we are far from the limit.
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
// Step 12: Start the page
// ---------------------------------------------------------------------------

// 12.1: here we connect every button and box to its function, then open the Home tab (setUpPage).
function setUpPage() {
  // 12.1.1: tab bar - each tab button open its tab.
  for (const tabName of TAB_NAMES) {
    $("tab-" + tabName).addEventListener("click", function () {
      showTab(tabName);
    });
  }

  // 12.1.2: Scan tab - the two buttons open the hidden photo inputs.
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

  // 12.1.3: Pantry tab and the forms.
  $("edit-form").addEventListener("submit", saveEditedItem);
  // A field's error go away as soon as user start fixing it.
  for (const formId of ["review-form", "edit-form"]) {
    $(formId).addEventListener("input", function (event) {
      clearFieldError(event.target);
      // If the label was the mistake behind "a made on date can't be in the future",
      // a new label take that date error away. Other date errors stay until date is fixed.
      if (event.target.name === "labelType") {
        const dateNote = $(formId + "-date-error");
        if (dateNote !== null && dateNote.textContent === MADE_ON_IN_FUTURE) {
          clearFieldError($(formId).elements.date);
        }
      }
    });
    // Clearing a half-typed date leave box value empty, same as before,
    // so no "input" event come. Once the box is fully empty, its error go away.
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

  // 12.1.4: Assistant tab - the ask form, the question box and the suggestion chips.
  $("ask-form").addEventListener("submit", submitQuestion);
  $("question").addEventListener("input", updateSendButton);
  $("question").addEventListener("input", updateQuestionCount);
  for (const chip of document.querySelectorAll("#suggestions .chip")) {
    chip.addEventListener("click", function () {
      sendQuestion(chip.textContent, false);
    });
  }
  // /?assistant=offline make the first question fail, so testers can see
  // the error and Try again before the real assistant is connected.
  if (new URLSearchParams(window.location.search).get("assistant") === "offline") {
    offlineTriesLeft = 1;
  }

  // 12.1.5: sample badges show while a switch is on: pantry is saved on this phone,
  // and assistant give sample answers instead of using the real API.
  $("sample-badge-pantry").hidden = !USE_SAMPLE_PANTRY;
  $("sample-badge-assistant").hidden = !USE_SAMPLE_ASSISTANT;

  // 12.1.6: Home tab buttons.
  // "Scan a package" open the camera right away (a file picker on a laptop). The photo
  // then show on Scan tab. It must happen in the same tap, or the phone won't open it.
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

  // 12.1.7: open Home tab first.
  showTab("home");

  // 12.1.8: VAE examples load in background, so the page don't wait for them.
  loadVaeSamples();
}

// 12.2: start everything (we call setUpPage).
setUpPage();
