import { useCallback, useState } from "react";
import { router, useLocalSearchParams } from "expo-router";
import { Text, TextInput, View } from "react-native";
import { api, normalizeSearch, validateAccount } from "./ApiService";
import { useSession } from "./Session";
import { useLoad } from "./useLoad";
import { Badge, Button, Card, LoadState, Page, styles, theme } from "./ui";

const decimal = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 2 });
const rupiah = new Intl.NumberFormat("id-ID", { style: "currency", currency: "IDR", maximumFractionDigits: 0 });

function Freshness({ stale }) {
  return stale ? <Badge>Data terakhir tersimpan</Badge> : null;
}

function ParkingCard({ park }) {
  const travel = park.distance_km == null ? null : park.distance_km < 1
    ? `${Math.round(park.distance_km * 1000)} m` : `${decimal.format(park.distance_km)} km`;
  return (
    <Card label={park.name} onPress={() => router.push({ pathname: "/parking/[id]", params: { id: String(park.id) } })}>
      <View style={styles.spread}>
        <Text style={styles.bold}>{park.name}</Text>
        {travel && <Text style={styles.quiet}>{travel}</Text>}
      </View>
      <Text style={styles.quiet}>{park.occupancy?.status_label || "Belum ada laporan terkini"}</Text>
      <Text style={styles.quiet}>
        {[park.official_fee != null && rupiah.format(park.official_fee), park.operating_hours].filter(Boolean).join(" · ")}
      </Text>
    </Card>
  );
}

function ParkingSection({ section }) {
  if (section.error) return <Card><Text style={styles.quiet}>{section.error}</Text></Card>;
  return (
    <View style={styles.stack}>
      <View style={styles.row}>
        {section.data.demo_data && <Badge>Data parkir demo</Badge>}
        <Freshness stale={section.stale} />
      </View>
      {section.data.items.length > 0
        ? section.data.items.map((park) => <ParkingCard key={park.id} park={park} />)
        : <Card><Text style={styles.quiet}>Belum ada lokasi parkir dalam pencarian ini.</Text></Card>}
    </View>
  );
}

function ReviewSection({ section }) {
  if (section.error) return <Card><Text style={styles.quiet}>{section.error}</Text></Card>;
  const { data } = section;
  return (
    <View style={styles.stack}>
      <View style={styles.row}>
        {data.demo && <Badge>Ulasan demonstrasi SpillSpot</Badge>}
        <Freshness stale={section.stale} />
      </View>
      <Text style={styles.quiet}>
        {data.rating === null ? "" : `${decimal.format(data.rating)}/5 · `}{data.count} ulasan · ID SpillSpot {data.providerId}
      </Text>
      {data.items.map((review, index) => (
        <Card key={`${review.author}-${index}`}>
          <View style={styles.spread}>
            <Text style={styles.bold}>{review.title}</Text>
            <Text style={styles.quiet}>{decimal.format(review.rating)}/5</Text>
          </View>
          <Text style={styles.text}>{review.body}</Text>
          <Text style={styles.quiet}>{review.author}</Text>
        </Card>
      ))}
    </View>
  );
}

export function DestinationList() {
  const [query, setQuery] = useState("");
  const load = useLoad(api.branches);
  const terms = normalizeSearch(query);
  const result = load.data?.data.items.filter((branch) => {
    const text = `${branch.name} ${branch.address || ""}`.toLowerCase();
    return terms.every((term) => text.includes(term));
  });
  return (
    <Page>
      <Text style={styles.display}>Cari parkir{"\n"}dekat tujuan.</Text>
      <Text style={styles.quiet}>Pilih cabang JalurBelajar untuk mencari parkir sekitar dan melihat ulasan SpillSpot.</Text>
      <TextInput accessibilityLabel="Cari nama atau alamat" style={styles.input} placeholderTextColor={theme.muted}
        value={query} maxLength={120} placeholder="Cari nama atau alamat" onChangeText={setQuery} autoCorrect={false} />
      <LoadState {...load} />
      {load.data && (
        <View style={styles.stack}>
          <Freshness stale={load.data.stale} />
          <Text style={styles.heading}>Destinasi</Text>
          {result.length === 0 && <Card><Text style={styles.quiet}>Tidak ada destinasi yang cocok.</Text></Card>}
          {result.map((branch) => (
            <Card key={branch.id} label={branch.name}
              onPress={() => router.push({ pathname: "/destination/[id]", params: { id: String(branch.id) } })}>
              <Text style={styles.bold}>{branch.name}</Text>
              <Text style={styles.quiet}>{branch.area || branch.address}</Text>
              {branch.data_source === "demo" && <Badge>Cabang demo dari JalurBelajar</Badge>}
            </Card>
          ))}
        </View>
      )}
    </Page>
  );
}

export function Destination() {
  const { id } = useLocalSearchParams();
  const [radius, setRadius] = useState(1.5);
  const getDetail = useCallback(() => api.destination(id, radius), [id, radius]);
  const load = useLoad(getDetail);
  const detail = load.data?.branch.data;
  return (
    <Page>
      <Text style={styles.heading}>Radius parkir</Text>
      <View style={styles.row}>
        {[0.5, 1.5, 3, 5].map((option) => (
          <Button key={option} selected={radius === option} secondary={radius !== option} onPress={() => setRadius(option)}>
            {option === 0.5 ? "500 m" : `${decimal.format(option)} km`}
          </Button>
        ))}
      </View>
      <LoadState {...load} />
      {detail && (
        <>
          <Card>
            <Text style={styles.heading}>{detail.name}</Text>
            <Text style={styles.quiet}>{detail.address}</Text>
            {detail.data_source === "demo" && <Badge>Cabang demo dari JalurBelajar</Badge>}
            <Freshness stale={load.data.branch.stale} />
            {detail.booking_available === false && <Text style={styles.quiet}>Pemesanan konsultasi belum tersedia.</Text>}
          </Card>
          <Text style={styles.heading}>Parkir terdekat</Text>
          <ParkingSection section={load.data.parking} />
          <Text style={styles.heading}>Ulasan SpillSpot</Text>
          <ReviewSection section={load.data.reviews} />
        </>
      )}
    </Page>
  );
}

export function Catalog() {
  const load = useLoad(api.catalog);
  return (
    <Page>
      <Text style={styles.display}>Katalog parkir</Text>
      <LoadState {...load} />
      {load.data && <ParkingSection section={load.data} />}
    </Page>
  );
}

export function ParkingDetail() {
  const { id } = useLocalSearchParams();
  const getLocation = useCallback(() => api.location(id), [id]);
  const load = useLoad(getLocation);
  const park = load.data?.details.data;
  return (
    <Page>
      <LoadState {...load} />
      {park && (
        <>
          <Text style={styles.display}>{park.name}</Text>
          <Freshness stale={load.data.details.stale} />
          {park.data_source === "demo" && <Badge>Data parkir demo</Badge>}
          <Card>
            <Text style={styles.heading}>Informasi lokasi</Text>
            <Text style={styles.text}>Tarif tercatat {park.official_fee == null ? "belum tersedia" : rupiah.format(park.official_fee)}</Text>
            <Text style={styles.text}>Jam operasional {park.operating_hours || "belum tersedia"}</Text>
            <Text style={styles.text}>Kapasitas {park.capacity ?? "belum tersedia"}</Text>
          </Card>
          <Card>
            <Text style={styles.heading}>Okupansi</Text>
            <Text style={styles.text}>
              {load.data.occupancy.error || load.data.occupancy.data?.status_label || "Belum ada laporan terkini"}
            </Text>
            <Freshness stale={load.data.occupancy.stale} />
          </Card>
          <Button onPress={load.refresh} secondary>Perbarui data</Button>
        </>
      )}
    </Page>
  );
}

export function Account() {
  const { token, setToken } = useSession();
  const getProfile = useCallback(() => token ? api.profile(token) : Promise.resolve(null), [token]);
  const load = useLoad(getProfile);
  return (
    <Page>
      <Text style={styles.display}>Akun ParkirKita</Text>
      {token ? (
        <>
          <LoadState {...load} />
          {load.data && <Card><Text style={styles.bold}>{load.data.data.name}</Text><Text style={styles.quiet}>{load.data.data.email}</Text></Card>}
          <Button secondary onPress={() => setToken(null)}>Keluar</Button>
        </>
      ) : <Button onPress={() => router.push("/login")}>Masuk atau daftar</Button>}
    </Page>
  );
}

export function Login() {
  const { setToken } = useSession();
  const [register, setRegister] = useState(false);
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit() {
    const error = validateAccount(form, register);
    if (error) { setMessage(error); return; }
    setBusy(true);
    setMessage("");
    const data = { ...form, email: form.email.trim(), name: form.name.trim() };
    try {
      if (register) await api.register(data);
      const result = await api.login(data);
      setToken(result.data.access_token);
      router.replace("/(tabs)/account");
    } catch (error) {
      setMessage(error.status === 409 ? "Email ini sudah terdaftar. Coba masuk." : error.message);
    } finally {
      setBusy(false);
    }
  }

  const field = (name, value) => setForm((state) => ({ ...state, [name]: value }));
  return (
    <Page>
      <Text style={styles.display}>{register ? "Buat akun" : "Masuk"}</Text>
      <Card>
        {register && (
          <View style={styles.stack}>
            <Text style={styles.bold}>Nama</Text>
            <TextInput accessibilityLabel="Nama" style={styles.input} value={form.name}
              onChangeText={(value) => field("name", value)} editable={!busy} maxLength={80} />
          </View>
        )}
        <Text style={styles.bold}>Email</Text>
        <TextInput accessibilityLabel="Email" style={styles.input} keyboardType="email-address"
          autoCapitalize="none" value={form.email} onChangeText={(value) => field("email", value)} editable={!busy} />
        <Text style={styles.bold}>Kata sandi</Text>
        <TextInput accessibilityLabel="Kata sandi" style={styles.input} secureTextEntry
          value={form.password} onChangeText={(value) => field("password", value)} editable={!busy} maxLength={128} />
        {message !== "" && <Text accessibilityRole="alert" style={styles.danger}>{message}</Text>}
        <Button onPress={submit} disabled={busy}>{busy ? "Memproses…" : register ? "Daftar dan masuk" : "Masuk"}</Button>
      </Card>
      <Button secondary disabled={busy} onPress={() => { setRegister(!register); setMessage(""); }}>
        {register ? "Sudah punya akun? Masuk" : "Belum punya akun? Daftar"}
      </Button>
    </Page>
  );
}
