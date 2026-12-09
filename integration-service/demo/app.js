const byId = (id) => document.getElementById(id);
const detail = byId("detail");
const detailStatus = byId("detail-status");
const list = byId("branches");
const branchStatus = byId("branch-status");
const radius = byId("radius");
const decimal = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 2 });
const rupiah = new Intl.NumberFormat("id-ID", {
  style: "currency",
  currency: "IDR",
  maximumFractionDigits: 0,
});

let branchSearch;
let destinationRequest;
let selectedId;

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

async function getJson(url, signal) {
  const response = await fetch(url, { signal });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

function message(container, text) {
  container.replaceChildren(element("p", text, "notice"));
}

function card(title, value) {
  const item = element("li", undefined, "card");
  const top = element("div", undefined, "card-top");
  top.append(element("strong", title), element("span", value));
  item.append(top);
  return item;
}

function renderParking(section) {
  const container = byId("parking");
  byId("parking-source").hidden = !section.data?.demo_data;
  byId("parking-cache").hidden = !section.stale;
  if (section.source === "unavailable") {
    const text = section.reason === "not_configured"
      ? "Mode API partner memerlukan key ParkirKita. Katalog publik bisa dipakai untuk demo."
      : "Data parkir sedang tidak dapat dimuat. Coba ubah radius atau pilih kembali destinasi.";
    message(container, text);
    return;
  }
  if (!section.data.items.length) {
    message(container, "Belum ada lokasi parkir dalam radius ini.");
    return;
  }
  const cards = element("ul", undefined, "cards");
  for (const parking of section.data.items) {
    const distance = parking.distance_km < 1
      ? `${Math.round(parking.distance_km * 1000)} m`
      : `${decimal.format(parking.distance_km)} km`;
    const item = card(parking.name, distance);
    const occupancy = parking.occupancy?.status_label || "Belum ada laporan terkini";
    item.append(element("p", occupancy, "status"));
    const info = [];
    if (parking.official_fee !== null && parking.official_fee !== undefined) {
      info.push(rupiah.format(parking.official_fee));
    }
    if (parking.operating_hours) info.push(parking.operating_hours);
    if (info.length) item.append(element("p", info.join(" · "), "status"));
    cards.append(item);
  }
  container.replaceChildren(cards);
}

function renderReviews(section) {
  const container = byId("reviews");
  const badge = byId("review-source");
  badge.hidden = !section.data?.demo_data;
  badge.textContent = section.source === "mock" ? "Ulasan demo lokal" : "Contoh live dari SpillSpot";
  byId("review-cache").hidden = !section.stale;
  if (section.source === "unavailable") {
    const text = {
      missing_place_id: "Destinasi ini belum terhubung dengan ulasan SpillSpot.",
      no_reviews: "Ulasan destinasi belum tersedia.",
      upstream_unavailable: "Ulasan sedang tidak dapat dimuat.",
    }[section.reason];
    message(container, text || "Ulasan destinasi belum tersedia.");
    return;
  }
  const { items, rating, count } = section.data;
  if (!items.length && !count) {
    message(container, "Belum ada ulasan untuk destinasi ini.");
    return;
  }
  const summary = element("p", undefined, "summary");
  if (rating !== null) {
    summary.append(element("strong", `${decimal.format(rating)}/5`), " · ");
  }
  summary.append(`${count} ulasan`);
  const cards = element("ul", undefined, "cards");
  for (const review of items) {
    const item = card(review.title, `${decimal.format(review.rating)}/5`);
    item.append(element("p", review.description), element("p", review.name, "status"));
    cards.append(item);
  }
  container.replaceChildren();
  if (section.source === "live" && section.data.demo_data) {
    const id = section.data.provider_place_id;
    const note = id ? `Respons contoh dari SpillSpot · ID ${id}` : "Respons contoh dari SpillSpot.";
    container.append(element("p", note, "summary"));
  }
  container.append(summary, cards);
}

async function selectDestination(id) {
  const isSame = selectedId === id;
  selectedId = id;
  destinationRequest?.abort();
  const request = new AbortController();
  destinationRequest = request;
  for (const choice of list.querySelectorAll("button")) {
    choice.setAttribute("aria-pressed", String(choice.dataset.id === id));
  }
  if (!isSame) detail.hidden = true;
  detailStatus.textContent = isSame ? "Memperbarui hasil…" : "Memuat detail destinasi…";
  const params = new URLSearchParams({ radius_km: radius.value });
  try {
    const data = await getJson(
      `/integration/branches/${encodeURIComponent(id)}?${params}`, request.signal,
    );
    if (request.signal.aborted) return;
    byId("destination-name").textContent = data.branch.data.name;
    byId("address").textContent = data.branch.data.address || "";
    const branchBadge = byId("branch-source");
    branchBadge.hidden = data.branch.source !== "mock" && data.branch.data.data_source !== "demo";
    branchBadge.textContent = data.branch.source === "mock" ? "Destinasi demo" : "Cabang demo dari JalurBelajar";
    byId("branch-cache").hidden = !data.branch.stale;
    byId("booking-status").hidden = data.branch.data.booking_available !== false;
    renderParking(data.parking);
    renderReviews(data.reviews);
    detailStatus.textContent = "";
    detail.hidden = false;
  } catch {
    if (request.signal.aborted) return;
    detailStatus.textContent = "Detail destinasi gagal dimuat. Pilih destinasi lagi untuk mencoba ulang.";
  }
}

async function searchBranches() {
  branchSearch?.abort();
  const request = new AbortController();
  branchSearch = request;
  branchStatus.textContent = "Mencari destinasi…";
  const params = new URLSearchParams({ q: byId("keyword").value.trim() });
  try {
    const result = await getJson(`/integration/branches?${params}`, request.signal);
    if (request.signal.aborted) return;
    list.replaceChildren();
    for (const branch of result.data) {
      const item = element("li");
      const choice = element("button", undefined, "choice");
      choice.type = "button";
      choice.dataset.id = branch.id;
      choice.setAttribute("aria-pressed", String(branch.id === selectedId));
      choice.append(element("strong", branch.name));
      if (branch.address) choice.append(element("small", branch.address));
      choice.addEventListener("click", () => selectDestination(branch.id));
      item.append(choice);
      list.append(item);
    }
    if (!result.data.length) {
      branchStatus.textContent = "Tidak ada destinasi yang cocok.";
      destinationRequest?.abort();
      selectedId = undefined;
      detail.hidden = true;
      detailStatus.textContent = "Ubah kata pencarian untuk memilih destinasi.";
      return;
    }
    const isDemo = result.source === "mock" || result.data.every((branch) => branch.data_source === "demo");
    const freshness = result.stale ? " · data terakhir tersimpan" : "";
    branchStatus.textContent = `${result.data.length} destinasi${isDemo ? " demo" : ""}${freshness}`;
    if (!result.data.some((branch) => branch.id === selectedId)) {
      selectDestination(result.data[0].id);
    }
  } catch {
    if (request.signal.aborted) return;
    branchStatus.textContent = "Daftar destinasi gagal dimuat. Coba cari lagi.";
  }
}

byId("search").addEventListener("submit", (event) => {
  event.preventDefault();
  searchBranches();
});
byId("radius-form").addEventListener("submit", (event) => event.preventDefault());
radius.addEventListener("change", () => {
  if (selectedId) selectDestination(selectedId);
});
searchBranches();
