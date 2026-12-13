const publicUrls = {
  core: process.env.EXPO_PUBLIC_PARKIRKITA_API || "https://kitamantap.stei.site/api",
  learning: process.env.EXPO_PUBLIC_JALURBELAJAR_API || "https://pawm-tst-jaya.stei.site/api",
  reviews: process.env.EXPO_PUBLIC_SPILLSPOT_API || "https://spillspot.alsy.online/api",
};

class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

function items(payload) {
  if (!Array.isArray(payload?.items)) throw new ApiError("Format daftar tidak sesuai.");
  return payload;
}

function branch(payload) {
  if (!payload?.name || !Number.isFinite(payload.latitude) || !Number.isFinite(payload.longitude)) {
    throw new ApiError("Tujuan belum memiliki koordinat yang valid.");
  }
  return payload;
}

function reviewList(payload) {
  if (!Array.isArray(payload?.konten) || !Number.isInteger(payload.jumlah)) {
    throw new ApiError("Format ulasan tidak sesuai.");
  }
  return {
    rating: payload.rating == null ? null : payload.rating / 10,
    count: payload.jumlah,
    demo: payload.demo_data === true,
    items: payload.konten.map((row) => ({
      author: row.nama, title: row.judul, body: row.deskripsi, rating: row.rating / 10,
    })),
  };
}

const optionalSection = (result, text) => result.status === "fulfilled"
  ? result.value : { data: null, stale: false, error: text };

export const normalizeSearch = (text) => text.trim().toLowerCase().split(/\s+/).filter(Boolean);

export function validateAccount({ name, email, password }, register) {
  if (register && (name.trim().length < 2 || name.trim().length > 80)) {
    return "Nama harus berisi 2 sampai 80 karakter.";
  }
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) return "Masukkan alamat email yang valid.";
  if (register && (password.length < 10 || password.length > 128)) {
    return "Kata sandi harus berisi 10 sampai 128 karakter.";
  }
  if (!password) return "Masukkan kata sandi.";
  return "";
}

export function createApi({ fetcher = fetch, urls = publicUrls, timeoutMs = 5000, cacheMs = 300000, now = Date.now } = {}) {
  const saved = new Map();

  async function request(url, { method = "GET", body, token, read = (v) => v, cache = true } = {}) {
    const headers = { Accept: "application/json" };
    if (body) headers["Content-Type"] = "application/json";
    if (token) headers.Authorization = `Bearer ${token}`;
    const cacheable = method === "GET" && !token && cache && cacheMs > 0;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const response = await fetcher(url, {
        method, headers, signal: controller.signal,
        body: body ? JSON.stringify(body) : undefined,
      });
      if (response.status === 401) throw new ApiError("Email, kata sandi, atau sesi tidak valid.", 401);
      if (!response.ok) throw new ApiError("Layanan tidak dapat memproses permintaan.", response.status);
      const data = read(await response.json());
      if (cacheable) {
        saved.delete(url);
        saved.set(url, { data, receivedAt: now() });
        if (saved.size > 64) saved.delete(saved.keys().next().value);
      }
      return { data, stale: false };
    } catch (error) {
      const previous = cacheable && saved.get(url);
      if (previous && error.status >= 400 && error.status < 500 && error.status !== 429) {
        saved.delete(url);
      } else if (previous && now() - previous.receivedAt <= cacheMs) {
        return { data: previous.data, stale: true };
      }
      if (error instanceof ApiError) throw error;
      throw new ApiError("Tidak bisa terhubung ke layanan. Coba lagi.");
    } finally {
      clearTimeout(timer);
    }
  }

  const catalog = (target, radius = 3) => {
    const params = target ? `?lat=${target.latitude}&lon=${target.longitude}&radius_km=${radius}` : "";
    return request(`${urls.core}/parking${params}`, { read: items });
  };

  async function mappedReviews(id, target) {
    const places = await request(`${urls.learning}/places`, { read: items });
    const place = places.data.items.find((entry) => String(entry.branch_id) === String(id));
    if (!place?.spillspot_place_id) {
      return { data: null, stale: places.stale, error: "Destinasi ini belum terhubung dengan ulasan SpillSpot." };
    }
    const placeId = encodeURIComponent(place.spillspot_place_id);
    const reviews = await request(`${urls.reviews}/review/${placeId}`, { read: reviewList });
    return {
      data: { ...reviews.data, providerId: place.spillspot_place_id,
        demo: reviews.data.demo || place.data_source === "demo" || target.data_source === "demo" },
      stale: places.stale || reviews.stale,
    };
  }

  return {
    branches: () => request(`${urls.learning}/branches`, { read: items }),
    async destination(id, radius) {
      const details = await request(`${urls.learning}/branches/${encodeURIComponent(id)}`, { read: branch });
      const [parking, reviews] = await Promise.allSettled([
        catalog(details.data, radius), mappedReviews(details.data.id, details.data),
      ]);
      return {
        branch: details,
        parking: optionalSection(parking, "Data parkir belum bisa dimuat."),
        reviews: optionalSection(reviews, "Ulasan SpillSpot belum bisa dimuat."),
      };
    },
    catalog,
    feeReports: (id) => request(`${urls.core}/parking/${encodeURIComponent(id)}/illegal-reports`, { read: items, cache: false }),
    reportFee: (token, body) => request(`${urls.core}/illegal-reports`, { method: "POST", token, body }),
    voteFee: (token, id, body) => request(`${urls.core}/illegal-reports/${encodeURIComponent(id)}/confirmations`, { method: "POST", token, body }),
    occupancyReports: (id) => request(`${urls.core}/parking/${encodeURIComponent(id)}/occupancy-reports?include_manual=true`, { read: items, cache: false }),
    reportOccupancy: (token, id, body) => request(`${urls.core}/parking/${encodeURIComponent(id)}/occupancy-reports`, { method: "POST", token, body }),
    async location(id) {
      const base = `${urls.core}/parking/${encodeURIComponent(id)}`;
      const [details, occupancy] = await Promise.allSettled([request(base), request(`${base}/occupancy`)]);
      if (details.status === "rejected") throw details.reason;
      return {
        details: details.value,
        occupancy: optionalSection(occupancy, "Okupansi belum bisa dimuat."),
      };
    },
    register({ name, email, password }) {
      return request(`${urls.core}/auth/register`, { method: "POST", body: { name, email, password } });
    },
    login({ email, password }) {
      return request(`${urls.core}/auth/login`, {
        method: "POST", body: { email, password },
        read: (value) => {
          if (!value?.access_token) throw new ApiError("Respons login tidak lengkap.");
          return value;
        },
      });
    },
    profile: (token) => request(`${urls.core}/auth/me`, { token }),
  };
}

export const api = createApi();
