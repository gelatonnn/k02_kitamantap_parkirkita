import snapshot from "./demoSnapshot.json";

const section = (data) => ({ data, stale: false });

function find(items, id, label) {
  const match = items.find((item) => String(item.id) === String(id));
  if (!match) throw new Error(`${label} ini tidak ada di data contoh.`);
  return match;
}

function distance(left, right) {
  const radians = Math.PI / 180;
  const latitude = (left.latitude - right.latitude) * radians;
  const longitude = (left.longitude - right.longitude) * radians;
  const a = Math.sin(latitude / 2) ** 2 +
    Math.cos(left.latitude * radians) * Math.cos(right.latitude * radians) * Math.sin(longitude / 2) ** 2;
  return 12742 * Math.asin(Math.min(1, Math.sqrt(a)));
}

export const demoApi = {
  async branches() {
    return section({ items: snapshot.branches });
  },
  async catalog() {
    return section({ demo_data: true, items: snapshot.parking });
  },
  async destination(id, radius) {
    const branch = find(snapshot.branches, id, "Tujuan");
    const items = snapshot.parking
      .map((park) => ({ ...park, distance_km: distance(branch, park) }))
      .filter((park) => park.distance_km <= radius)
      .sort((left, right) => left.distance_km - right.distance_km);

    return {
      branch: section(branch),
      parking: section({ demo_data: true, items }),
      reviews: section(snapshot.reviews[id]),
    };
  },
  async location(id) {
    const park = find(snapshot.parking, id, "Parkir");
    return { details: section(park), occupancy: section(park.occupancy) };
  },
};
