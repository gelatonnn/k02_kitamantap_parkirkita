import { Tabs } from "expo-router";
import { StyleSheet, Text, View } from "react-native";
import { palette, theme } from "../../src/ui";

function icon(symbol) {
  return ({ color, focused }) => <View style={[styles.icon, focused && styles.activeIcon]}>
    <Text style={{ color, fontSize: 18, fontWeight: "800" }}>{symbol}</Text>
  </View>;
}

export default function TabsLayout() {
  return (
    <Tabs screenOptions={{
      headerTintColor: theme.ink,
      headerStyle: { backgroundColor: theme.paper },
      headerShadowVisible: false,
      tabBarActiveTintColor: theme.green,
      tabBarInactiveTintColor: theme.muted,
      tabBarStyle: { backgroundColor: theme.surface, borderTopColor: theme.line },
      tabBarLabelStyle: { fontSize: 11, fontWeight: "700" },
    }}>
      <Tabs.Screen name="index" options={{ title: "Tujuan", headerTitle: "ParkirKita", tabBarIcon: icon("⌖") }} />
      <Tabs.Screen name="catalog" options={{ title: "Parkir", tabBarIcon: icon("P") }} />
      <Tabs.Screen name="account" options={{ title: "Akun", tabBarIcon: icon("◉") }} />
    </Tabs>
  );
}

const styles = StyleSheet.create({
  icon: { width: 48, height: 24, borderRadius: 12, alignItems: "center", justifyContent: "center" },
  activeIcon: { backgroundColor: palette.sand },
});
