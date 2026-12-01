// Set your Pico IP (e.g. "http://192.168.1.50/") or a public cloud API URL.
const ENDPOINT = "https://iece-lab-default-rtdb.asia-southeast1.firebasedatabase.app/seat1.json";

const TOTAL_SEATS = 4;
// S1 is live from the Pico (0 = free, 1 = taken). S2..S4 are null (not available).
const seats = [0, null, null, null];

let isLive = false;
let isStaffMode = false;
let lastUpdated = Date.now();
let searchQuery = "";
const ALERT_THRESHOLD_MS = 3 * 60 * 1000;
const takenSince = new Array(TOTAL_SEATS).fill(null);
const alertedSeats = new Array(TOTAL_SEATS).fill(false);

const FREE_ICON = `
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
    <path d="M5 10V7a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v3"/>
    <path d="M3 11a2 2 0 0 1 2-2h1a2 2 0 0 1 2 2v3h8v-3a2 2 0 0 1 2-2h1a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-5z"/>
    <path d="M6 18v2M18 18v2"/>
  </svg>`;

const TAKEN_ICON = `
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
    <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
    <circle cx="12" cy="7" r="4"/>
  </svg>`;

function render() {
  const grid = document.getElementById("seat-grid");
  grid.innerHTML = "";

  let freeCount = 0;
  let activeCount = 0;
  const now = Date.now();
  seats.forEach((state, idx) => {
    if (state === 1) {
      if (takenSince[idx] === null) takenSince[idx] = now;
    } else {
      takenSince[idx] = null;
      alertedSeats[idx] = false;
    }

    const id = "S" + (idx + 1);
    const isNA = state === null;
    const isFree = state === 0;
    if (!isNA) {
      activeCount++;
      if (isFree) freeCount++;
    }

    const tile = document.createElement("div");
    tile.className = "seat-tile " + (isNA ? "na" : isFree ? "free" : "taken");
    if (searchQuery && !id.toLowerCase().includes(searchQuery)) {
      tile.classList.add("dimmed");
    }
    tile.setAttribute("aria-label", `${id}: ${isNA ? "Not available" : isFree ? "Free" : "Taken"}`);
    tile.innerHTML = `${isFree ? FREE_ICON : TAKEN_ICON}<span class="seat-id">${isNA ? id + " · N/A" : id}</span>`;
    grid.appendChild(tile);
  });

  const fullPct = activeCount ? Math.round(((activeCount - freeCount) / activeCount) * 100) : 0;
  document.getElementById("hero-count").textContent =
    `${freeCount} seat${freeCount === 1 ? "" : "s"} free right now`;
  document.getElementById("progress-label").textContent = `Hall is ${fullPct}% full`;
  document.getElementById("progress-fill").style.width = `${fullPct}%`;

  const secs = Math.max(0, Math.round((Date.now() - lastUpdated) / 1000));
  document.getElementById("hero-meta").textContent =
    `Yohsin Hall · updated ${secs < 3 ? "just now" : secs + " s ago"}`;

  checkStaffAlerts();
}

function checkStaffAlerts() {
  if (!isStaffMode) return;
  const now = Date.now();
  seats.forEach((state, idx) => {
    if (state === 1 && takenSince[idx] !== null && now - takenSince[idx] >= ALERT_THRESHOLD_MS && !alertedSeats[idx]) {
      alertedSeats[idx] = true;
      alert(`Alert: Seat S${idx + 1} has been taken for more than 3 minutes.`);
    }
  });
}

async function pollPico() {
  if (!ENDPOINT) return;
  try {
    const res = await fetch(ENDPOINT, { cache: "no-store" });
    const data = await res.json();
    // Supports {"seat": 0|1}, {"state": "free"|"occupied"|...}, or {"seats": [0,1,...]}
    if (Array.isArray(data.seats)) {
      data.seats.slice(0, TOTAL_SEATS).forEach((val, i) => {
        seats[i] = val ? 1 : 0;
      });
    } else if (typeof data.state === "string") {
      seats[0] = data.state === "free" ? 0 : 1;
    } else if (typeof data.seat === "number") {
      seats[0] = data.seat ? 1 : 0;
    }
    isLive = true;
    lastUpdated = Date.now();
  } catch {
    isLive = false;
  }
  render();
}

// Student / Staff toggle
const btnStudent = document.getElementById("btn-student");
const btnStaff = document.getElementById("btn-staff");
const pageTitle = document.getElementById("page-title");
const pageSubtitle = document.getElementById("page-subtitle");

function setMode(isStaff) {
  isStaffMode = isStaff;
  btnStudent.classList.toggle("active", !isStaff);
  btnStaff.classList.toggle("active", isStaff);
  btnStudent.setAttribute("aria-selected", String(!isStaff));
  btnStaff.setAttribute("aria-selected", String(isStaff));
  pageTitle.textContent = isStaff ? "Staff" : "Students";
  pageSubtitle.textContent = isStaff
    ? "Monitor hall occupancy and seat status"
    : "Find a free seat before you walk in";
  checkStaffAlerts();
}

btnStudent.addEventListener("click", () => setMode(false));
btnStaff.addEventListener("click", () => setMode(true));

render();
pollPico();
setInterval(pollPico, 3000);
setInterval(render, 5000);
