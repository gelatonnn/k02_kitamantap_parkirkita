import { compareFee, mapUrl } from "../src/ParkingTools";
import { createApi } from "../src/ApiService";

test("compares rupiah including zero, empty reference, and grouped input", () => {
  expect(compareFee(" 5.000 ", 2000)).toEqual({ asked: 5000, difference: 3000 });
  expect(compareFee("2000", 2000).difference).toBe(0);
  expect(compareFee("0", 2000).difference).toBe(-2000);
  expect(compareFee("2000", 0).difference).toBe(2000);
  expect(compareFee("2000", null).difference).toBeNull();
  expect(compareFee("", 2000)).toBeNull();
  for (const bad of ["-3", "1.2", "5,000", "abc", "10000000000000000"]) {
    expect(compareFee(bad, 2000).error).toBeTruthy();
  }
});

test("map link uses the saved coordinate and rejects missing or invalid points", () => {
  expect(mapUrl({ latitude: -6.8915, longitude: 107.6107 })).toBe("https://www.google.com/maps/search/?api=1&query=-6.8915%2C107.6107");
  for (const bad of [null, {}, { latitude: 91, longitude: 10 }, { latitude: 0, longitude: Infinity }]) {
    expect(mapUrl(bad)).toBeNull();
  }
});

test("sends authenticated reports and votes only to ParkirKita with the observed coordinates", async () => {
  const fetcher = jest.fn(async () => ({ ok: true, status: 200, json: async () => ({ items: [] }) }));
  const core = "https://core.example/api";
  const client = createApi({ fetcher, urls: { core } });
  const point = { latitude: -6.89, longitude: 107.61 };
  const report = { location_id: 2, requested_fee: 5000, description: "Diminta di pintu keluar", ...point };
  await client.feeReports(2);
  await client.reportFee("test", report);
  await client.voteFee("test", 4, { vote: "confirm", ...point });
  const [list, create, vote] = fetcher.mock.calls;
  expect(list[0]).toBe(core + "/parking/2/illegal-reports");
  expect(list[1].headers.Authorization).toBeUndefined();
  expect(create[0]).toBe(core + "/illegal-reports");
  expect(vote[0]).toBe(core + "/illegal-reports/4/confirmations");
  for (const [, options] of [create, vote]) {
    expect(options.method).toBe("POST");
    expect(options.headers.Authorization).toBe("Bearer test");
  }
  expect(JSON.parse(create[1].body)).toEqual(report);
  expect(JSON.parse(vote[1].body)).toEqual({ vote: "confirm", ...point });
});
