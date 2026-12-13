const amounts = new Intl.NumberFormat("id-ID");
export const money = (value) => `Rp${amounts.format(value)}`;
export const vehicleName = (value) => ({ motor: "Motor", car: "Mobil", both: "Motor dan mobil" }[value] || "Belum tercatat");

export function compareFee(input, fee) {
  if (!input.trim()) return null;
  if (!/^(?:\d+|\d{1,3}(?:\.\d{3})+)$/.test(input.trim())) return { error: "Tulis nominal rupiah, misalnya 5000 atau 5.000." };
  const asked = Number(input.trim().replace(/\./g, ""));
  if (!Number.isSafeInteger(asked)) return { error: "Nominalnya terlalu besar." };
  return { asked, difference: Number.isFinite(fee) ? asked - fee : null };
}

export function hasPoint(point) {
  return Number.isFinite(point?.latitude) && Math.abs(point.latitude) <= 90 &&
    Number.isFinite(point?.longitude) && Math.abs(point.longitude) <= 180;
}

export function mapUrl(point) {
  if (!hasPoint(point)) return null;
  return `https://www.google.com/maps/search/?api=1&query=${point.latitude}%2C${point.longitude}`;
}
