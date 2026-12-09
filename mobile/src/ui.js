import { ActivityIndicator, Platform, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";

export const theme = {
  ink: "#182C27", muted: "#52625C", paper: "#F4F2E8", surface: "#FFFDF6",
  line: "#D6DACD", green: "#244639", accent: "#9A3A23", soft: "#E7EEE4",
};

export const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: theme.paper },
  content: { width: "100%", maxWidth: 720, alignSelf: "center", padding: 20, paddingBottom: 36, gap: 16 },
  display: {
    fontFamily: Platform.select({ android: "serif", ios: "Georgia", default: "Georgia" }),
    fontSize: 35, lineHeight: 42, color: theme.ink, letterSpacing: -0.6,
  },
  heading: { fontSize: 21, fontWeight: "700", color: theme.ink },
  text: { color: theme.ink, fontSize: 15, lineHeight: 22 },
  quiet: { color: theme.muted, fontSize: 14, lineHeight: 21 },
  danger: { color: theme.accent, fontSize: 14, lineHeight: 21 },
  box: { padding: 15, backgroundColor: theme.surface, borderRadius: 14, borderWidth: 1, borderColor: theme.line, gap: 6 },
  stack: { gap: 8 },
  row: { flexDirection: "row", alignItems: "center", flexWrap: "wrap", gap: 8 },
  spread: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 8 },
  bold: { color: theme.ink, fontSize: 16, fontWeight: "700", flexShrink: 1 },
  badge: { color: theme.accent, fontSize: 12, fontWeight: "700", paddingVertical: 4, paddingHorizontal: 8, borderRadius: 10, backgroundColor: "#F4E6D7", alignSelf: "flex-start" },
  input: { backgroundColor: theme.surface, borderWidth: 1, borderColor: "#AEBBB0", borderRadius: 10, minHeight: 48, paddingHorizontal: 12, color: theme.ink, fontSize: 16 },
  action: { borderRadius: 11, minHeight: 46, paddingVertical: 11, paddingHorizontal: 15, backgroundColor: theme.green, alignItems: "center", justifyContent: "center" },
  actionLight: { backgroundColor: theme.soft },
  actionText: { color: "white", fontSize: 14, fontWeight: "700" },
  pressed: { opacity: 0.75 },
});

export function Page({ children }) {
  return <ScrollView style={styles.page} contentContainerStyle={styles.content}
    keyboardShouldPersistTaps="handled">{children}</ScrollView>;
}

export function Card({ children, onPress, label }) {
  if (!onPress) return <View style={styles.box}>{children}</View>;
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={label} onPress={onPress}
      style={({ pressed }) => [styles.box, pressed && styles.pressed]}>
      {children}
    </Pressable>
  );
}

export function Button({ children, onPress, secondary = false, disabled = false, selected }) {
  return (
    <Pressable accessibilityRole="button" accessibilityState={{ disabled, selected }}
      disabled={disabled} onPress={onPress} style={({ pressed }) => [
        styles.action, secondary && styles.actionLight, (pressed || disabled) && styles.pressed,
      ]}>
      <Text style={[styles.actionText, secondary && { color: theme.green }]}>{children}</Text>
    </Pressable>
  );
}

export function Badge({ children }) {
  return <Text style={styles.badge}>{children}</Text>;
}

export function LoadState({ loading, error, refresh }) {
  if (loading) return <Card><ActivityIndicator color={theme.green} /><Text style={styles.quiet}>Memuat data…</Text></Card>;
  if (error) return <Card><Text accessibilityRole="alert" style={styles.danger}>{error}</Text><Button onPress={refresh}>Coba lagi</Button></Card>;
  return null;
}
