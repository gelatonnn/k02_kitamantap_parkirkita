import { Image, StyleSheet } from "react-native";
import { palette } from "./ui";

const illustrations = {
  ganesha: require("../assets/destination-ganesha.jpg"),
  dago: require("../assets/destination-dago.jpg"),
  tamansari: require("../assets/destination-tamansari.jpg"),
};
const defaultIllustration = require("../assets/destination-city.jpg");

export function DestinationArt({ destination, cover = false }) {
  const area = [destination.name, destination.area, destination.address]
    .filter(Boolean).join(" ").toLowerCase();
  const neighborhood = area.match(/\b(ganesha|dago|tamansari)\b/)?.[1];
  const source = illustrations[neighborhood] ?? defaultIllustration;
  return <Image source={source} style={cover ? art.cover : art.thumbnail} resizeMode="cover"
    accessible={cover} accessibilityLabel={cover ? "Ilustrasi suasana tujuan" : undefined} />;
}

const art = StyleSheet.create({
  thumbnail: {
    width: 78,
    height: 64,
    borderRadius: 10,
    backgroundColor: palette.sand,
  },
  cover: {
    width: "100%",
    height: 156,
    borderRadius: 10,
    marginBottom: 5,
    backgroundColor: palette.sand,
  },
});
