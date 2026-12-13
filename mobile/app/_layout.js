import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { ExploreProvider } from "../src/Explore";
import { SessionProvider } from "../src/Session";
import { PinProvider } from "../src/ParkingPin";
import { theme } from "../src/ui";

export default function Root() {
  return (
    <SessionProvider>
      <ExploreProvider>
      <PinProvider>
      <StatusBar style="dark" />
      <Stack screenOptions={{
        headerStyle: { backgroundColor: theme.paper },
        headerShadowVisible: false,
        headerTintColor: theme.ink,
        contentStyle: { backgroundColor: theme.paper },
      }}>
        <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
        <Stack.Screen name="destination/[id]" options={{ title: "Detail tujuan" }} />
        <Stack.Screen name="parking/[id]" options={{ title: "Detail parkir" }} />
        <Stack.Screen name="login" options={{ title: "Akun ParkirKita" }} />
      </Stack>
      </PinProvider>
      </ExploreProvider>
    </SessionProvider>
  );
}
