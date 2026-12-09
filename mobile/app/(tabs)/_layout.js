import { Tabs } from "expo-router";
import { Text } from "react-native";
import { theme } from "../../src/ui";

function icon(symbol) {
  return ({ color }) => <Text style={{ color, fontSize: 21, fontWeight: "700" }}>{symbol}</Text>;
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
    }}>
      <Tabs.Screen name="index" options={{ title: "Tujuan", headerTitle: "ParkirKita", tabBarIcon: icon("⌖") }} />
      <Tabs.Screen name="catalog" options={{ title: "Parkir", tabBarIcon: icon("P") }} />
      <Tabs.Screen name="account" options={{ title: "Akun", tabBarIcon: icon("◉") }} />
    </Tabs>
  );
}
