import { useCallback, useRef, useState } from "react";
import { router } from "expo-router";
import { Text, View } from "react-native";
import { api } from "./ApiService";
import { phonePoint } from "./ParkingPin";
import { useSession } from "./Session";
import { useLoad } from "./useLoad";
import { Badge, Button, Card, LoadState, styles } from "./ui";

const levels = { empty: "Masih banyak tempat", moderate: "Hampir penuh", full: "Penuh" };
const signIn = () => router.push({ pathname: "/login", params: { returnToParking: "1" } });

function ReportForm({ park, demo, onEstimate, sample, setSample }) {
  const { token, setToken } = useSession();
  const [level, setLevel] = useState(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const writing = useRef(false);
  const getReports = useCallback(() => demo ? Promise.resolve(null) : api.occupancyReports(park.id), [demo, park.id]);
  const history = useLoad(getReports);
  const pending = demo ? (sample ? [sample] : []) : history.data?.data.pending_manual;
  const manualAvailable = Array.isArray(pending);

  async function submit(mode, report) {
    if (writing.current) return;
    writing.current = true;
    setBusy(true);
    setMessage("");
    try {
      if (demo) {
        if (mode === "manual") setSample({ id: 1, occupancy: level });
        else {
          onEstimate({ status_label: levels[report?.occupancy || level] });
          if (mode === "confirm") setSample(null);
        }
      } else {
        const body = mode === "manual"
          ? { mode, occupancy: level }
          : { ...await phonePoint(), mode, ...(report ? { report_id: report.id } : { occupancy: level }) };
        const { data } = await api.reportOccupancy(token, park.id, body);
        if (data.updated_estimate) onEstimate(data.updated_estimate);
        history.refresh();
      }
      setMessage(mode === "manual" ? "Laporan menunggu konfirmasi pengguna lain di lokasi."
        : mode === "confirm" ? "Laporan terkonfirmasi. Estimasi sudah diperbarui." : "Laporan tersimpan. Estimasi sudah diperbarui.");
      setLevel(null);
    } catch (error) {
      const messages = {
        401: "Sesi habis. Masuk lagi untuk melanjutkan.",
        403: "Kamu perlu berada dalam 500 m dari lokasi parkir.",
        409: mode === "manual" ? "Kamu masih punya laporan yang menunggu konfirmasi."
          : "Laporan sudah tidak tersedia atau dibuat oleh akunmu sendiri.",
      };
      setMessage(messages[error.status] || error.message);
      if (error.status === 401) setToken(null);
      if (error.status === 409) history.refresh();
    } finally {
      writing.current = false;
      setBusy(false);
    }
  }

  return <>
    {demo && <Badge>Simulasi laporan</Badge>}
    <Text style={styles.bold}>Bagaimana kondisi parkirnya?</Text>
    <View style={styles.row}>
      {Object.entries(levels).map(([value, label]) =>
        <Button key={value} selected={level === value} secondary={level !== value} disabled={busy}
          onPress={() => setLevel(value)}>{label}</Button>)}
    </View>
    {demo || token ? <>
      <Button disabled={!level || busy} onPress={() => submit("gps")}>
        {demo ? "Simulasikan lapor pakai GPS" : "Kirim pakai GPS"}
      </Button>
      {manualAvailable && <Button secondary disabled={!level || busy || (demo && !!sample)} onPress={() => submit("manual")}>
        Kirim manual tanpa GPS
      </Button>}
    </> : <Button onPress={signIn}>Masuk untuk melapor</Button>}
    {manualAvailable && <Text style={styles.quiet}>Laporan manual perlu dikonfirmasi pengguna lain di lokasi dalam 30 menit.</Text>}
    {!demo && <LoadState {...history} error={history.error && "Laporan manual belum bisa dimuat."} />}
    {!demo && history.data && !manualAvailable && <Text style={styles.quiet}>Laporan manual belum tersedia di server ini.</Text>}
    {!!message && <Text accessibilityLiveRegion="polite" style={styles.text}>{message}</Text>}
    {!!pending?.length && <Text style={styles.bold}>Laporan manual</Text>}
    {pending?.map(report => <View key={report.id} style={styles.box}>
      <Badge>Menunggu konfirmasi</Badge>
      <Text style={styles.bold}>{levels[report.occupancy]}</Text>
      {demo || token ? <Button secondary disabled={busy} onPress={() => submit("confirm", report)}>
        {demo ? "Simulasikan konfirmasi pengguna lain" : "Konfirmasi dengan GPS"}
      </Button> : <Button secondary onPress={signIn}>Masuk untuk konfirmasi</Button>}
    </View>)}
    {manualAvailable && !demo && <Button secondary disabled={busy} onPress={history.refresh}>Perbarui laporan manual</Button>}
  </>;
}

export function OccupancyReport({ park, demo, section }) {
  const [open, setOpen] = useState(false);
  const [updated, setUpdated] = useState(null);
  const [sample, setSample] = useState(null);
  return <Card>
    <Text style={styles.heading}>Kondisi parkir</Text>
    <Text style={styles.text}>{updated?.status_label || section.error || section.data?.status_label || "Belum ada laporan terkini"}</Text>
    {!updated && section.stale && <Badge>Terakhir dimuat</Badge>}
    <Button secondary onPress={() => setOpen(!open)}>{open ? "Tutup laporan kondisi" : "Lapor kondisi parkir"}</Button>
    {open && <ReportForm park={park} demo={demo} onEstimate={setUpdated} sample={sample} setSample={setSample} />}
  </Card>;
}
