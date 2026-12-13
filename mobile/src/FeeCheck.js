import { useCallback, useRef, useState } from "react";
import { Text, TextInput, View } from "react-native";
import { router } from "expo-router";
import { api } from "./ApiService";
import { useExplore } from "./Explore";
import { phonePoint } from "./ParkingPin";
import { compareFee, money } from "./ParkingTools";
import { useSession } from "./Session";
import { useLoad } from "./useLoad";
import { Badge, Button, Card, LoadState, styles } from "./ui";

const statusLabels = { pending: "Menunggu konfirmasi", verified: "Terverifikasi", rejected: "Ditolak" };

function FeeForm({ park, demo }) {
  const { token, setToken } = useSession();
  const { sampleReports, setSampleReports } = useExplore();
  const [input, setInput] = useState("");
  const [description, setDescription] = useState("");
  const [feedback, setFeedback] = useState("");
  const [busy, setBusy] = useState(false);
  const lock = useRef(false);
  const getReports = useCallback(() => demo ? Promise.resolve(null) : api.feeReports(park.id), [park.id, demo]);
  const reportList = useLoad(getReports);
  const records = demo ? sampleReports.filter(r => r.location_id === park.id) : reportList.data?.data.items;
  const result = compareFee(input, park.official_fee);
  const difference = result?.difference;
  const canReport = difference > 0 || difference === null;
  const signIn = () => router.push({ pathname: "/login", params: { returnToParking: "1" } });

  async function send(reportId, vote) {
    if (lock.current) return;
    if (!vote && (!canReport || description.trim().length < 10)) return;
    lock.current = true;
    setBusy(true);
    setFeedback("");
    try {
      if (demo) {
        setSampleReports(prev => [{ id: (prev[0]?.id || 0) + 1, location_id: park.id, description: description.trim(),
          requested_fee: result.asked, status: "pending" }, ...prev]);
      } else {
        const point = await phonePoint();
        if (vote) await api.voteFee(token, reportId, { vote, ...point });
        else await api.reportFee(token, { location_id: park.id, description: description.trim(), requested_fee: result.asked, ...point });
        reportList.refresh();
      }
      if (!vote) { setDescription(""); setInput(""); }
      setFeedback(demo ? "Laporan contoh tersimpan selama sesi ini." : vote ? "Tanggapanmu sudah tercatat." : "Laporan terkirim dan menunggu konfirmasi.");
    } catch (e) {
      const errors = {
        401: "Sesi habis. Masuk lagi untuk mengirim.",
        403: vote ? "Pastikan jarakmu maksimal 500 m. Pelapor tidak bisa menilai laporan sendiri." : "Kamu perlu berada dalam 500 m dari lokasi parkir.",
        409: "Laporan sudah selesai atau kamu sudah memberi tanggapan.",
      };
      setFeedback(errors[e.status] || e.message);
      if (e.status === 401) setToken(null);
      if (e.status === 409) reportList.refresh();
    } finally { lock.current = false; setBusy(false); }
  }
  return <>
    <Text style={styles.quiet}>Tarif tercatat {park.official_fee == null ? "belum tersedia" : money(park.official_fee)}. Cocokkan untuk kendaraan dan durasi yang sama.</Text>
    <Text style={styles.bold}>Berapa yang diminta?</Text>
    <TextInput accessibilityLabel="Tarif yang diminta" placeholder="Misalnya 5.000" keyboardType="number-pad"
      style={styles.input} value={input} editable={!busy} onChangeText={v => { setInput(v); setFeedback(""); }} maxLength={20} />
    {result && <Text accessibilityLiveRegion="polite" style={result.error ? styles.danger : styles.bold}>
      {result.error || (difference === null ? "Belum ada tarif pembanding untuk lokasi ini." : difference === 0
        ? "Pas dengan tarif tercatat." : `${money(Math.abs(difference))} lebih ${difference > 0 ? "mahal" : "murah"} dari tarif tercatat.`)}
    </Text>}
    {canReport && <>
      <Text style={styles.quiet}>{demo ? "Latihan laporan di perangkat ini." : "Ada yang perlu dilaporkan? Saat kamu kirim, GPS dipakai untuk mengecek jarak ke lokasi."}</Text>
      <TextInput style={styles.input} accessibilityLabel="Catatan laporan tarif" placeholder="Ceritakan yang terjadi (min. 10 karakter)"
        multiline maxLength={1000} value={description} editable={!busy} onChangeText={setDescription} />
      {demo || token ? <Button disabled={busy || description.trim().length < 10} onPress={() => send()}>{demo ? "Coba kirim laporan contoh" : "Kirim laporan tarif"}</Button>
        : <Button onPress={signIn}>Masuk untuk melapor</Button>}
    </>}
    {!!feedback && <Text accessibilityLiveRegion="polite" style={styles.text}>{feedback}</Text>}
    <Text style={styles.heading}>{demo ? "Laporan contoh sesi ini" : "Laporan di lokasi ini"}</Text>
    {!demo && <LoadState {...reportList} error={reportList.error && "Laporan belum bisa dimuat."} />}
    {records?.length === 0 && <Text style={styles.quiet}>Belum ada laporan.</Text>}
    {records?.map(r => <View key={r.id} style={styles.box}>
      <Badge>{statusLabels[r.status] || "Status belum tersedia"}</Badge>
      {r.requested_fee != null && <Text style={styles.bold}>Diminta {money(r.requested_fee)}</Text>}
      <Text style={styles.text}>{r.description}</Text>
      {!demo && r.status === "pending" && (token ? <View style={styles.row}>
        <Button secondary disabled={busy} onPress={() => send(r.id, "confirm")}>Saya lihat juga</Button>
        <Button secondary disabled={busy} onPress={() => send(r.id, "reject")}>Tidak sesuai</Button>
      </View> : <Button secondary onPress={signIn}>Masuk untuk menanggapi</Button>)}
    </View>)}
  </>;
}

export function FeeCheck({ park, demo }) {
  const [open, setOpen] = useState(false);
  return <Card>
    <Text style={styles.heading}>Cek tarif parkir</Text>
    {open && <FeeForm park={park} demo={demo} />}
    <Button secondary onPress={() => setOpen(!open)}>{open ? "Tutup cek tarif" : "Cek tarif yang diminta"}</Button>
  </Card>;
}
