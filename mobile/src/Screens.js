import { useCallback, useEffect, useRef, useState } from "react";
import { router, useLocalSearchParams } from "expo-router";
import { Pressable, Text, TextInput, View } from "react-native";
import { api, normalizeSearch, validateAccount } from "./ApiService";
import { demoApi } from "./DemoApi";
import { DestinationArt } from "./DestinationArt";
import { ParkingCompare } from "./ParkingCompare";
import { FeeCheck } from "./FeeCheck";
import { OccupancyReport } from "./OccupancyReport";
import { RememberParking, SavedParking } from "./ParkingPin";
import { useExplore } from "./Explore";
import { DestinationHero, MissionCard, PlaceTile } from "./ExploreVisuals";
import { useSession } from "./Session";
import { useLoad } from "./useLoad";
import { Badge, Button, Card, LoadState, Page, styles, theme } from "./ui";

const decimal = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 2 });
const rupiah = new Intl.NumberFormat("id-ID", { style: "currency", currency: "IDR", maximumFractionDigits: 0 });

function Freshness({ stale }) {
  return stale ? <Badge>Terakhir dimuat</Badge> : null;
}

function DemoNotice() {
  const { demo, setDemo } = useExplore();
  if (!demo) return null;
  return <Card>
    <View style={styles.spread}>
      <Badge>Mode contoh</Badge>
      <Pressable accessibilityRole="button" onPress={() => setDemo(false)} hitSlop={10}>
        <Text style={styles.bold}>Kembali ke live</Text>
      </Pressable>
    </View>
    <Text style={styles.quiet}>Salinan data demo, tanpa koneksi ke API.</Text>
  </Card>;
}

function ParkingCard({ park }) {
  const travel = park.distance_km == null ? null : park.distance_km < 1
    ? `${Math.round(park.distance_km * 1000)} m` : `${decimal.format(park.distance_km)} km`;
  return (
    <Card label={park.name} onPress={() => router.push({ pathname: "/parking/[id]", params: { id: String(park.id) } })}>
      <View style={styles.placeRow}>
        <PlaceTile glyph="P" parking />
        <View style={styles.placeInfo}>
          <Text style={styles.bold}>{park.name}</Text>
          <Text style={styles.quiet}>{park.occupancy?.status_label || "Belum ada laporan terkini"}</Text>
          <Text style={styles.quiet}>
            {[park.official_fee != null && rupiah.format(park.official_fee), park.operating_hours].filter(Boolean).join(" · ")}
          </Text>
        </View>
        {travel ? <Text style={styles.distance}>{travel}</Text> : <Text style={styles.chevron}>›</Text>}
      </View>
    </Card>
  );
}

function ParkingSection({ section, vehicle = "all" }) {
  if (section.error) return <Card><Text style={styles.quiet}>{section.error}</Text></Card>;
  const matches = section.data.items.filter((park) =>
    vehicle === "all" || park.vehicle_type === "both" || park.vehicle_type === vehicle);
  return (
    <View style={styles.stack}>
      <View style={styles.row}>
        {section.data.demo_data && <Badge>Data parkir demo</Badge>}
        <Freshness stale={section.stale} />
      </View>
      <ParkingCompare parks={matches} key={vehicle} />
      {matches.length > 0
        ? matches.map((park) => <ParkingCard key={park.id} park={park} />)
        : <Card><Text style={styles.quiet}>Belum ada parkir yang cocok.</Text></Card>}
    </View>
  );
}

function ReviewSection({ section }) {
  if (section.error) return <Card><Text style={styles.quiet}>{section.error}</Text></Card>;
  const { data } = section;
  return (
    <View style={styles.stack}>
      <View style={styles.row}>
        {data.demo && <Badge>Ulasan contoh</Badge>}
        <Freshness stale={section.stale} />
      </View>
      <Card><View style={styles.spread}>
        <Text style={styles.sectionTitle}>{data.rating === null ? "Belum ada rating" : `★ ${decimal.format(data.rating)}/5`}</Text>
        <Text style={styles.quiet}>{data.count} ulasan</Text>
      </View><Text style={styles.quiet}>ID SpillSpot {data.providerId}</Text></Card>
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
  const { demo, setDemo } = useExplore();
  const load = useLoad(demo ? demoApi.branches : api.branches);
  const terms = normalizeSearch(query);
  const result = load.data?.data.items.filter((branch) => {
    const text = `${branch.name} ${branch.address || ""}`.toLowerCase();
    return terms.every((term) => text.includes(term));
  });
  return (
    <Page>
      <DestinationHero />
      <SavedParking />
      <DemoNotice />
      <View style={styles.searchBox}>
        <TextInput accessibilityLabel="Cari nama atau alamat" style={styles.searchInput} placeholderTextColor={theme.muted}
          value={query} maxLength={120} placeholder="Cari tujuan, misalnya Ganesha" returnKeyType="search" onChangeText={setQuery} autoCorrect={false} />
        {query.length > 0 && <Pressable accessibilityRole="button" accessibilityLabel="Hapus pencarian"
          hitSlop={8} onPress={() => setQuery("")} style={{ padding: 10 }}><Text style={styles.chevron}>×</Text></Pressable>}
      </View>
      <MissionCard />
      <LoadState {...load} error={load.error && "Daftar tujuan belum bisa dibuka."}
        alternative={!demo && <Button secondary onPress={() => setDemo(true)}>Coba data contoh</Button>} />
      {load.data && (
        <View style={styles.stack}>
          <Freshness stale={load.data.stale} />
          <View style={styles.spread}><Text style={styles.sectionTitle}>{terms.length ? "Hasil pencarian" : "Tujuan"}</Text>
            <Text style={styles.count}>{result.length} tujuan</Text></View>
          {result.length === 0 && <Card><Text style={styles.quiet}>Belum ketemu. Coba nama atau daerah lain.</Text></Card>}
          {result.map((branch) => (
            <Card key={branch.id} label={branch.name}
              onPress={() => router.push({ pathname: "/destination/[id]", params: { id: String(branch.id) } })}>
              <View style={styles.placeRow}>
                <DestinationArt destination={branch} />
                <View style={styles.placeInfo}>
                  <Text style={styles.bold}>{branch.name}</Text>
                  <Text style={styles.quiet}>{branch.area || branch.address}</Text>
                  {branch.data_source === "demo" && <Badge>Titik demo</Badge>}
                </View>
                <Text style={styles.chevron}>›</Text>
              </View>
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
  const [panel, setPanel] = useState("parking");
  const { demo, complete } = useExplore();
  const service = demo ? demoApi : api;
  const lastRadius = useRef(null);
  const getDetail = useCallback(async () => ({
    ...await service.destination(id, radius), requestedRadius: radius, isExample: demo,
  }), [service, id, radius, demo]);
  const load = useLoad(getDetail);
  const detail = load.data?.branch.data;

  useEffect(() => {
    if (!load.data || load.data.isExample !== demo) return;
    complete("destination");
    if (load.data.parking.data) {
      const previous = lastRadius.current;
      const current = { id, demo, radius: load.data.requestedRadius };
      if (previous?.id === id && previous.demo === demo && previous.radius !== current.radius) complete("radius");
      lastRadius.current = current;
    }
    if (panel === "reviews" && load.data.reviews.data?.items.length) complete("reviews");
  }, [load.data, panel, id, demo, complete]);

  return (
    <Page>
      <DemoNotice />
      {panel === "parking" && <><Text style={styles.heading}>Radius parkir</Text>
      <View style={styles.row}>
        {[0.5, 1.5, 3, 5].map((option) => (
          <Button key={option} selected={radius === option} secondary={radius !== option} onPress={() => setRadius(option)}>
            {option === 0.5 ? "500 m" : `${decimal.format(option)} km`}
          </Button>
        ))}
      </View></>}
      <LoadState {...load} />
      {detail && (
        <>
          <Card>
            <DestinationArt destination={detail} cover />
            <Text style={styles.heading}>{detail.name}</Text>
            <Text style={styles.quiet}>{detail.area || detail.address}</Text>
            {detail.data_source === "demo" && <Badge>Titik demo JalurBelajar</Badge>}
            <Freshness stale={load.data.branch.stale} />
          </Card>
          <View style={styles.segmentBar}>
            {[["parking", "Parkir terdekat", load.data.parking.data?.items?.length], ["reviews", "Ulasan SpillSpot", load.data.reviews.data?.count]].map(([key, title, count]) => (
              <Pressable key={key} accessibilityRole="tab" accessibilityState={{ selected: panel === key }}
                onPress={() => setPanel(key)} style={[styles.segment, panel === key && { backgroundColor: theme.surface }]}>
                <Text style={{ color: panel === key ? theme.green : theme.muted, fontWeight: "700", textAlign: "center" }}>
                  {title}{count != null ? ` · ${count}` : ""}
                </Text>
              </Pressable>
            ))}
          </View>
          {panel === "parking" ? <ParkingSection section={load.data.parking} /> : <ReviewSection section={load.data.reviews} />}
        </>
      )}
    </Page>
  );
}

export function Catalog() {
  const { demo, setDemo } = useExplore();
  const load = useLoad(demo ? demoApi.catalog : api.catalog);
  const [vehicle, setVehicle] = useState("all");
  return (
    <Page>
      <Text style={styles.display}>Katalog parkir</Text>
      <DemoNotice />
      <View style={styles.row}>
        {[["all", "Semua"], ["motor", "Motor"], ["car", "Mobil"]].map(([value, label]) => (
          <Button key={value} selected={vehicle === value} secondary={vehicle !== value} onPress={() => setVehicle(value)}>
            {label}
          </Button>
        ))}
      </View>
      <LoadState {...load} error={load.error && "Katalog parkir belum bisa dibuka."}
        alternative={!demo && <Button secondary onPress={() => setDemo(true)}>Coba data contoh</Button>} />
      {load.data && <ParkingSection section={load.data} vehicle={vehicle} />}
    </Page>
  );
}

export function ParkingDetail() {
  const { id } = useLocalSearchParams();
  const { demo, complete } = useExplore();
  const service = demo ? demoApi : api;
  const getLocation = useCallback(() => service.location(id), [service, id]);
  const load = useLoad(getLocation);
  const park = load.data?.details.data;
  useEffect(() => {
    if (park) complete("parking");
  }, [park, complete]);
  return (
    <Page>
      <DemoNotice />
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
          <OccupancyReport key={`occupancy-${id}-${demo}`} park={park} demo={demo} section={load.data.occupancy} />
          <Button onPress={load.refresh} secondary>Perbarui data</Button>
          <FeeCheck key={`fee-${id}-${demo}`} park={park} demo={demo} />
          <RememberParking key={`pin-${id}-${demo}`} park={park} demo={demo} />
        </>
      )}
    </Page>
  );
}

export function Account() {
  const { token, setToken } = useSession();
  const { demo, setDemo } = useExplore();
  const getProfile = useCallback(() => token ? api.profile(token) : Promise.resolve(null), [token]);
  const load = useLoad(getProfile);
  return (
    <Page>
      <Text style={styles.display}>Akunmu</Text>
      {token ? (
        <>
          <LoadState {...load} />
          {load.data && <Card><Text style={styles.bold}>{load.data.data.name}</Text><Text style={styles.quiet}>{load.data.data.email}</Text></Card>}
          <Button secondary onPress={() => setToken(null)}>Keluar</Button>
        </>
      ) : <Button onPress={() => router.push("/login")}>Masuk atau daftar</Button>}
      <MissionCard />
      <Button secondary onPress={() => {
        setDemo(!demo);
        router.navigate("/(tabs)");
      }}>{demo ? "Kembali ke live" : "Coba data contoh"}</Button>
    </Page>
  );
}

export function Login() {
  const { returnToParking } = useLocalSearchParams();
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
      if (returnToParking === "1" && router.canGoBack()) router.back();
      else router.replace("/(tabs)/account");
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
