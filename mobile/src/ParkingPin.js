import { createContext, useContext, useEffect, useRef, useState } from "react";
import { Linking, Text, TextInput } from "react-native";
import AsyncStorage from "@react-native-async-storage/async-storage";
import * as Location from "expo-location";
import { Badge, Button, Card, styles } from "./ui";
import { hasPoint, mapUrl } from "./ParkingTools";

const storageKey = "parkirkita.parking-pin.v1";
const PinContext = createContext(null);

export async function phonePoint() {
  let permission;
  try {
    permission = await Location.requestForegroundPermissionsAsync();
  } catch {
    throw new Error("Izin lokasi belum bisa dibuka. Periksa pengaturan lokasi perangkat.");
  }
  if (!permission.granted) throw new Error("Izinkan akses lokasi saat aplikasi dipakai untuk memakai GPS.");
  try {
    const { coords } = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.High, maximumAge: 0, timeout: 15000 });
    if (hasPoint(coords)) return { latitude: coords.latitude, longitude: coords.longitude };
  } catch {}
  throw new Error("GPS belum menemukan posisimu. Coba lagi di tempat yang lebih terbuka.");
}

export function PinProvider({ children }) {
  const [pin, setPin] = useState(null);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState("");
  const [revision, retry] = useState(0);
  const writing = useRef(false);
  useEffect(() => {
    let active = true;
    AsyncStorage.getItem(storageKey).then(raw => {
      const saved = raw && JSON.parse(raw);
      if (saved && (!hasPoint(saved) || typeof saved.name !== "string")) throw new Error();
      if (active) { setPin(saved); setReady(true); setError(""); }
    }).catch(() => { if (active) setError("Titik parkir tersimpan belum bisa dibuka."); });
    return () => { active = false; };
  }, [revision]);

  async function write(next) {
    if (!ready || writing.current) throw new Error("Tunggu sebentar, lalu coba lagi.");
    writing.current = true;
    try {
      if (next) await AsyncStorage.setItem(storageKey, JSON.stringify(next));
      else await AsyncStorage.removeItem(storageKey);
      setPin(next);
    } catch {
      throw new Error("Penyimpanan perangkat belum bisa diakses.");
    } finally {
      writing.current = false;
    }
  }
  return <PinContext.Provider value={{ pin, ready, write, error, retry: () => retry(v => v + 1) }}>{children}</PinContext.Provider>;
}

export function SavedParking() {
  const { pin, write, error, retry } = useContext(PinContext);
  const [removing, setRemoving] = useState(false);
  const [notice, setNotice] = useState("");
  if (error) return <Card><Text style={styles.danger}>{error}</Text><Button secondary onPress={retry}>Muat ulang titik</Button></Card>;
  if (!pin) return null;
  async function openMap() {
    try { await Linking.openURL(mapUrl(pin)); }
    catch { setNotice("Peta belum bisa dibuka. Coba lagi."); }
  }
  async function remove() {
    try { await write(null); setRemoving(false); setNotice(""); }
    catch (e) { setNotice(e.message); }
  }
  return <Card>
    <Badge>{pin.example ? "Titik parkir contoh" : "Parkir tersimpan"}</Badge>
    <Text style={styles.heading}>{pin.name}</Text>
    {!!pin.note && <Text style={styles.bold}>{pin.note}</Text>}
    <Text style={styles.quiet}>{pin.source === "gps" ? "Posisi HP" : "Titik lokasi di katalog"} · {new Date(pin.time).toLocaleString("id-ID")}</Text>
    <Button onPress={openMap}>Buka titik di peta</Button>
    {removing ? <>
      <Text style={styles.quiet}>Hapus titik dan catatan parkir ini dari perangkat?</Text>
      <Button onPress={remove}>Ya, hapus titik</Button>
      <Button secondary onPress={() => setRemoving(false)}>Batal</Button>
    </> : <Button secondary onPress={() => setRemoving(true)}>Sudah ambil kendaraan</Button>}
    {!!notice && <Text accessibilityRole="alert" style={styles.danger}>{notice}</Text>}
  </Card>;
}

export function RememberParking({ park, demo }) {
  const { pin, ready, write, error, retry } = useContext(PinContext);
  const [open, setOpen] = useState(false);
  const [source, setSource] = useState("catalog");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const lock = useRef(false);
  async function save() {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    setMessage("");
    try {
      const point = source === "gps" ? await phonePoint() : park;
      if (!hasPoint(point)) throw new Error("Lokasi ini belum punya koordinat. Gunakan posisi HP.");
      await write({ name: park.name, id: park.id, latitude: point.latitude, longitude: point.longitude,
        source, example: demo || park.data_source === "demo", note: note.trim(), time: Date.now() });
      setOpen(false);
      setMessage("Titik tersimpan. Buka beranda saat mau kembali.");
    } catch (e) { setMessage(e.message); }
    finally { lock.current = false; setBusy(false); }
  }
  return <Card>
    <Text style={styles.heading}>Ingat tempat parkir</Text>
    {error && <><Text style={styles.danger}>{error}</Text><Button secondary onPress={retry}>Muat ulang titik</Button></>}
    {open ? <>
      <Text style={styles.quiet}>Pilih titik yang mau kamu buka lagi nanti.</Text>
      <Button selected={source === "catalog"} secondary={source !== "catalog"} disabled={busy || !hasPoint(park)} onPress={() => setSource("catalog")}>Titik lokasi di katalog</Button>
      {!demo && <Button selected={source === "gps"} secondary={source !== "gps"} disabled={busy} onPress={() => setSource("gps")}>Posisi HP sekarang</Button>}
      <Text style={styles.bold}>Patokan kendaraan (opsional)</Text>
      <TextInput accessibilityLabel="Patokan kendaraan" placeholder="Misalnya B2, dekat lift biru" style={styles.input}
        value={note} maxLength={180} editable={!busy} onChangeText={setNote} />
      {pin && <Text style={styles.quiet}>Titik ini akan menggantikan simpanan di {pin.name}.</Text>}
      <Button onPress={save} disabled={busy || !ready || (source === "catalog" && !hasPoint(park))}>{busy ? "Menyimpan…" : pin ? "Ganti titik tersimpan" : "Simpan titik"}</Button>
      <Button secondary disabled={busy} onPress={() => { setOpen(false); setMessage(""); }}>Batal</Button>
    </> : <Button disabled={!ready} onPress={() => { setOpen(true); setMessage(""); setSource(!demo && !hasPoint(park) ? "gps" : "catalog"); setNote(pin?.id === park.id ? pin.note : ""); }}>Tandai tempat parkir</Button>}
    {!!message && <Text accessibilityLiveRegion="polite" style={styles.text}>{message}</Text>}
  </Card>;
}
