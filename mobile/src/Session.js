import { createContext, useContext, useState } from "react";

const Session = createContext(null);

export function SessionProvider({ children }) {
  const [token, setToken] = useState(null);
  return <Session.Provider value={{ token, setToken }}>{children}</Session.Provider>;
}

export function useSession() {
  return useContext(Session);
}
