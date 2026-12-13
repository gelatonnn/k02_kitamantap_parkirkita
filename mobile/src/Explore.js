import { createContext, useCallback, useContext, useState } from "react";

export const missions = [
  { id: "destination", title: "Buka detail tujuan", icon: "⌖" },
  { id: "radius", title: "Bandingkan dua radius parkir", icon: "◎" },
  { id: "reviews", title: "Baca ulasan tempat", icon: "★" },
  { id: "parking", title: "Buka detail lokasi parkir", icon: "P" },
];

export const missionPoints = 25;

const ExploreContext = createContext(null);

export function ExploreProvider({ children }) {
  const [completed, setCompleted] = useState([]);
  const [demo, setDemo] = useState(false);
  const [sampleReports, setSampleReports] = useState([]);
  const complete = useCallback((id) => {
    setCompleted((current) => current.includes(id) ? current : [...current, id]);
  }, []);

  return <ExploreContext.Provider value={{ completed, complete, demo, setDemo, sampleReports, setSampleReports }}>
    {children}
  </ExploreContext.Provider>;
}

export function useExplore() {
  return useContext(ExploreContext);
}
