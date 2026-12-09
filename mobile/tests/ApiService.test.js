import { createApi, normalizeSearch, validateAccount } from "../src/ApiService";

const urls = {
  core: "https://core.example/api",
  learning: "https://learning.example/api",
  reviews: "https://reviews.example/api",
};
const target = { id: 1, name: "Ganesha", latitude: -6.8915, longitude: 107.6107, data_source: "demo" };
const place = { branch_id: 1, spillspot_place_id: "1", data_source: "demo" };
const sample = {
  rating: 48, jumlah: 1,
  konten: [{ nama: "Penguji", judul: "Oke", deskripsi: "Contoh", rating: 50 }],
};
const response = (body, status = 200) => ({
  ok: status >= 200 && status < 300,
  status,
  json: async () => body,
});

test("uses both partner APIs and the public parking catalog for one destination", async () => {
  const fetcher = jest.fn(async (url) => {
    const payload = {
      [`${urls.learning}/branches/1`]: target,
      [`${urls.learning}/places`]: { items: [place] },
      [`${urls.reviews}/review/1`]: sample,
      [`${urls.core}/parking?lat=-6.8915&lon=107.6107&radius_km=1.5`]: { items: [{ id: 1 }], demo_data: true },
    };
    if (!(url in payload)) throw new Error(url);
    return response(payload[url]);
  });
  const result = await createApi({ fetcher, urls }).destination("1", 1.5);
  expect(fetcher).toHaveBeenCalledTimes(4);
  expect(result.branch.data.name).toBe("Ganesha");
  expect(result.reviews.data).toMatchObject({ rating: 4.8, providerId: "1", count: 1, demo: true });
  expect(result.parking.data.items[0].id).toBe(1);
  expect(fetcher.mock.calls.every(([, options]) => !options.headers.Authorization)).toBe(true);
});

test("preserves the destination and empty parking when the review provider fails", async () => {
  const fetcher = jest.fn(async (url) => {
    if (url.includes("/branches/")) return response(target);
    if (url.endsWith("/places")) return response({ items: [place] });
    if (url.includes("/review/")) return response({}, 503);
    return response({ items: [] });
  });
  const detail = await createApi({ fetcher, urls }).destination("1", 0.5);
  expect(detail.reviews).toMatchObject({ data: null, error: "Ulasan SpillSpot belum bisa dimuat." });
  expect(detail.parking.data.items).toEqual([]);
  expect(detail.branch.data.id).toBe(1);
});

test("uses a labelled cached catalog for temporary failures and expires it", async () => {
  let now = 0;
  const fetcher = jest.fn().mockResolvedValue(response({ items: [target] }));
  const client = createApi({ fetcher, urls, cacheMs: 50, now: () => now });
  expect((await client.branches()).stale).toBe(false);
  fetcher.mockRejectedValue(new Error("connection offline"));
  now = 20;
  expect(await client.branches()).toMatchObject({ stale: true, data: { items: [target] } });
  now = 51;
  await expect(client.branches()).rejects.toThrow("Tidak bisa terhubung");
});

test("aborts a stalled request and returns an understandable error", async () => {
  const fetcher = jest.fn((url, { signal }) => new Promise((_, reject) => {
    signal.addEventListener("abort", () => reject(new Error("aborted")));
  }));
  await expect(createApi({ fetcher, urls, timeoutMs: 1 }).branches()).rejects.toThrow("Tidak bisa terhubung");
});

test("validates account forms locally and normalizes the search text", () => {
  expect(validateAccount({ name: "", email: "bad", password: "" }, false)).toMatch(/email/);
  expect(validateAccount({ name: "Demo", email: "uji@example.com", password: "short" }, true)).toMatch(/10/);
  expect(validateAccount({ name: "Demo", email: "uji@example.com", password: "demo-password" }, true)).toBe("");
  expect(normalizeSearch("  CaBang   DAGO ")).toEqual(["cabang", "dago"]);
});

test("keeps authentication requests outside the public data cache", async () => {
  const fetcher = jest.fn()
    .mockResolvedValueOnce(response({ access_token: "unit-test" }))
    .mockResolvedValueOnce(response({ name: "Demo" }))
    .mockResolvedValueOnce(response({}, 401));
  const client = createApi({ fetcher, urls });
  const login = await client.login({ email: "uji@example.com", password: "unit-test-only" });
  await client.profile(login.data.access_token);
  expect(fetcher.mock.calls[1][1].headers.Authorization).toBe("Bearer unit-test");
  await expect(client.profile(login.data.access_token)).rejects.toMatchObject({ status: 401 });
});
