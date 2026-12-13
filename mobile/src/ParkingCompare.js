import { useState } from "react";
import { Text, View } from "react-native";
import { Button, Card, palette, styles } from "./ui";
import { money, vehicleName } from "./ParkingTools";

const rows = [
  ["Tarif tercatat", (p) => p.official_fee == null ? "Belum tercatat" : money(p.official_fee)],
  ["Kendaraan", (p) => vehicleName(p.vehicle_type)],
  ["Jam buka", (p) => p.operating_hours || "Belum tercatat"],
  ["Kapasitas", (p) => p.capacity == null ? "Belum tercatat" : `${p.capacity} kendaraan`],
  ["Kondisi terakhir", (p) => p.occupancy?.status_label || "Belum ada laporan terkini"],
];

export function ParkingCompare({ parks }) {
  const [active, setActive] = useState(false);
  const [ids, setIds] = useState([]);
  if (parks.length < 2) return null;
  const chosen = ids.map(id => parks.find(p => p.id === id)).filter(Boolean);
  const fields = parks.some(p => Number.isFinite(p.distance_km))
    ? [["Jarak dari tujuan", p => Number.isFinite(p.distance_km) ? `${Math.round(p.distance_km * 1000)} m` : "Belum diketahui"], ...rows] : rows;
  function toggle(id) {
    setIds(current => {
      const visible = current.filter(v => parks.some(p => p.id === v));
      if (visible.includes(id)) return visible.filter(v => v !== id);
      return visible.length < 2 ? [...visible, id] : visible;
    });
  }
  if (!active) return <Button secondary onPress={() => setActive(true)}>Bandingkan dua parkir</Button>;
  return <Card>
    <Text style={styles.heading}>Bandingkan parkir</Text>
    <Text style={styles.quiet}>Pilih dua lokasi. Ketuk lagi untuk mengganti pilihan.</Text>
    {parks.map(p => {
      const index = chosen.findIndex(item => item.id === p.id);
      return <Button key={p.id} selected={index >= 0} secondary={index < 0} disabled={index < 0 && chosen.length === 2}
        onPress={() => toggle(p.id)}>{index >= 0 ? `${index === 0 ? "A" : "B"} · ` : ""}{p.name}</Button>;
    })}
    {chosen.length === 2 && <View style={{ gap: 10, paddingVertical: 10 }}>
      <View style={styles.placeRow}>{chosen.map((p, i) => <View key={p.id} style={{ flex: 1, alignSelf: "stretch", borderRadius: 10, padding: 10, backgroundColor: i ? palette.sand : palette.seafoam }}>
        <Text style={styles.bold}>{i ? "B" : "A"} · {p.name}</Text>
      </View>)}</View>
      {fields.map(([label, format]) => <View key={label} style={{ gap: 3, borderBottomWidth: 1, borderColor: palette.sand, paddingBottom: 7 }}>
        <Text style={styles.quiet}>{label}</Text>
        <View style={styles.placeRow}>{chosen.map(p => <Text key={p.id} style={[styles.bold, { flex: 1 }]}>{format(p)}</Text>)}</View>
      </View>)}
    </View>}
    <Button secondary onPress={() => { setActive(false); setIds([]); }}>Tutup perbandingan</Button>
  </Card>;
}
