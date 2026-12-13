import { useCallback, useEffect, useRef, useState } from "react";
import { useFocusEffect } from "expo-router";
import { AccessibilityInfo, Animated, Easing, Modal, Platform, Pressable, StyleSheet, Text, useWindowDimensions, View } from "react-native";
import { missionPoints, missions, useExplore } from "./Explore";
import { Button, palette, styles, theme } from "./ui";

const routeStops = [0, 0.34, 0.5, 0.84, 1];

export function DestinationHero() {
  const position = useRef(new Animated.Value(0)).current;
  const compact = useWindowDimensions().width < 380;
  const [reduceMotion, setReduceMotion] = useState(true);

  useEffect(() => {
    if (Platform.OS === "web") {
      const query = window.matchMedia("(prefers-reduced-motion: reduce)");
      const update = () => setReduceMotion(query.matches);
      update();
      query.addEventListener("change", update);
      return () => query.removeEventListener("change", update);
    }

    let active = true;
    AccessibilityInfo.isReduceMotionEnabled().then((value) => {
      if (active) setReduceMotion(value);
    }).catch(() => {});
    const subscription = AccessibilityInfo.addEventListener("reduceMotionChanged", setReduceMotion);
    return () => {
      active = false;
      subscription.remove();
    };
  }, []);

  useFocusEffect(useCallback(() => {
    if (reduceMotion) return;
    const animation = Animated.loop(Animated.timing(position, {
      toValue: 1, duration: 7000, easing: Easing.linear, useNativeDriver: Platform.OS !== "web",
      isInteraction: false,
    }));
    animation.start();
    return () => {
      animation.stop();
      position.setValue(0);
    };
  }, [position, reduceMotion]));

  const translateX = position.interpolate({ inputRange: routeStops, outputRange: [0, 85, 85, 0, 0] });
  const translateY = position.interpolate({ inputRange: routeStops, outputRange: [0, 0, 52, 52, 0] });
  const rotation = position.interpolate({
    inputRange: [0, 0.32, 0.36, 0.48, 0.52, 0.82, 0.86, 0.98, 1],
    outputRange: ["0deg", "0deg", "90deg", "90deg", "180deg", "180deg", "270deg", "270deg", "360deg"],
  });

  return <View style={visual.hero}>
    <Text accessibilityRole="header" style={[visual.heroTitle, compact && visual.heroTitleSmall]}>Mau parkir{"\n"}di mana?</Text>
    <Text style={visual.heroText}>Cari tujuan, cek parkir di sekitarnya.</Text>
    <View pointerEvents="none" aria-hidden accessibilityElementsHidden importantForAccessibility="no-hide-descendants"
      style={[visual.map, compact && visual.mapSmall]}>
      <View style={visual.road} />
      <View style={visual.block}>
        <View style={visual.building} />
        <View style={[visual.building, visual.buildingSmall]} />
        <Text style={visual.pin}>P</Text>
      </View>
      <View style={visual.sun} />
      <Animated.View style={[visual.car, { transform: [{ translateX }, { translateY }, { rotate: rotation }] }]}>
        <View style={visual.windshield} />
      </Animated.View>
    </View>
  </View>;
}

export function MissionCard() {
  const { completed } = useExplore();
  const [visible, setVisible] = useState(false);
  const count = completed.length;
  const points = count * missionPoints;
  const finished = count === missions.length;
  const close = () => setVisible(false);

  return <>
    <Pressable accessibilityRole="button" accessibilityLabel={`Misi parkir, ${count} dari ${missions.length} selesai`}
      onPress={() => setVisible(true)} style={({ pressed }) => [visual.missionCard, pressed && styles.pressed]}>
      <View style={visual.missionMark}><Text style={visual.markText}>{finished ? "★" : "⚑"}</Text></View>
      <View style={visual.missionBody}>
        <View style={styles.spread}>
          <Text style={styles.bold}>{finished ? "Lencana Pemandu" : "Misi parkir"}</Text>
          <Text style={visual.points}>{points} poin</Text>
        </View>
        <View accessibilityRole="progressbar" accessibilityValue={{ min: 0, max: missions.length, now: count }} style={visual.progress}>
          {missions.map((mission) => <View key={mission.id}
            style={[visual.progressStep, completed.includes(mission.id) && visual.progressFilled]} />)}
        </View>
        <Text style={styles.quiet}>{count}/{missions.length} selesai · Lihat misi</Text>
      </View>
    </Pressable>
    <Modal visible={visible} transparent animationType="fade" onRequestClose={close}>
      <View style={visual.overlay}>
        <Pressable accessibilityRole="button" accessibilityLabel="Tutup misi" onPress={close} style={StyleSheet.absoluteFill} />
        <View accessibilityViewIsModal style={visual.sheet}>
          <View style={styles.spread}>
            <Text accessibilityRole="header" style={styles.sectionTitle}>Misi parkir</Text>
            <Text style={visual.points}>{points} poin</Text>
          </View>
          <Text style={styles.quiet}>{finished ? "Lencana Pemandu sudah terbuka!" : "Selesaikan empat misi untuk membuka lencana Pemandu."}</Text>
          {missions.map((mission) => {
            const done = completed.includes(mission.id);
            return <View key={mission.id} style={visual.missionRow}>
              <Text style={visual.rowMark}>{done ? "✓" : mission.icon}</Text>
              <Text style={[styles.text, visual.missionBody]}>{mission.title}</Text>
              <Text style={styles.quiet}>{done ? "Selesai" : `+${missionPoints}`}</Text>
            </View>;
          })}
          <Button onPress={close}>{finished ? "Tutup" : "Lanjut cari parkir"}</Button>
        </View>
      </View>
    </Modal>
  </>;
}

export function PlaceTile({ glyph = "⌖", parking = false }) {
  return <View aria-hidden accessibilityElementsHidden importantForAccessibility="no-hide-descendants"
    style={[visual.placeTile, parking && visual.parkingTile]}>
    <View style={visual.tileLine} /><Text style={visual.tileGlyph}>{glyph}</Text>
  </View>;
}

const visual = StyleSheet.create({
  hero: { minHeight: 157, justifyContent: "center", gap: 8, padding: 18, overflow: "hidden", borderRadius: 24, backgroundColor: palette.navy },
  heroTitle: { maxWidth: "65%", color: palette.sand, fontSize: 35, lineHeight: 37, fontWeight: "800", letterSpacing: -1.2 },
  heroTitleSmall: { fontSize: 28, lineHeight: 32 },
  heroText: { maxWidth: "56%", color: palette.sand, fontSize: 14, lineHeight: 19 },
  map: { position: "absolute", right: 6, top: 21, width: 139, height: 129, overflow: "hidden" },
  mapSmall: { right: -9, transform: [{ scale: 0.79 }] },
  road: { position: "absolute", left: 13, top: 21, width: 105, height: 71, borderRadius: 14, borderWidth: 10, borderColor: palette.teal },
  block: { position: "absolute", left: 31, top: 38, width: 66, height: 38, borderRadius: 6, backgroundColor: "#366263" },
  building: { position: "absolute", width: 11, height: 19, left: 9, top: 8, borderRadius: 2, backgroundColor: palette.seafoam },
  buildingSmall: { width: 8, height: 11, left: 23, top: 16 },
  pin: { position: "absolute", right: 6, top: 5, height: 28, width: 23, borderRadius: 7, textAlign: "center", lineHeight: 28, color: theme.ink, backgroundColor: palette.peach, fontWeight: "900", fontSize: 16 },
  sun: { position: "absolute", top: 3, right: 7, width: 14, height: 14, borderRadius: 7, backgroundColor: palette.sand },
  car: { position: "absolute", left: 9, top: 20, width: 17, height: 11, borderRadius: 4, backgroundColor: palette.coral, justifyContent: "center", alignItems: "center", borderColor: palette.sand, borderWidth: 1 },
  windshield: { backgroundColor: theme.ink, borderRadius: 2, width: 6, height: 7 },
  missionCard: { flexDirection: "row", alignItems: "center", gap: 12, padding: 12, borderRadius: 17, borderWidth: 1, borderColor: theme.line, backgroundColor: theme.surface },
  missionMark: { width: 45, height: 45, borderRadius: 14, alignItems: "center", justifyContent: "center", backgroundColor: palette.sand },
  markText: { fontSize: 23, fontWeight: "800", color: theme.ink },
  missionBody: { flex: 1, gap: 5 },
  points: { color: theme.ink, fontSize: 13, fontWeight: "800", backgroundColor: palette.peach, overflow: "hidden", borderRadius: 12, paddingHorizontal: 9, paddingVertical: 4 },
  progress: { flexDirection: "row", gap: 4 },
  progressStep: { flex: 1, height: 5, borderRadius: 4, backgroundColor: "#E8DDD2" },
  progressFilled: { backgroundColor: palette.teal },
  overlay: { flex: 1, backgroundColor: "#21384399", justifyContent: "flex-end", alignItems: "center" },
  sheet: { width: "100%", maxWidth: 560, backgroundColor: theme.surface, borderTopLeftRadius: 24, borderTopRightRadius: 24, padding: 20, paddingBottom: 32, gap: 12 },
  missionRow: { flexDirection: "row", alignItems: "center", gap: 10, minHeight: 43, borderBottomWidth: 1, borderBottomColor: theme.line },
  rowMark: { width: 31, textAlign: "center", paddingVertical: 4, borderRadius: 9, overflow: "hidden", backgroundColor: palette.seafoam, color: theme.ink, fontWeight: "800" },
  placeTile: { width: 51, height: 51, borderRadius: 12, backgroundColor: palette.seafoam, overflow: "hidden", justifyContent: "center", alignItems: "center" },
  parkingTile: { backgroundColor: palette.sand },
  tileLine: { width: 60, height: 7, backgroundColor: "#FFFFFF77", position: "absolute", transform: [{ rotate: "-38deg" }] },
  tileGlyph: { color: theme.ink, fontSize: 22, fontWeight: "800" },
});
