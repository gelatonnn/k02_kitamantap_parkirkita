import { useEffect, useState } from "react";

export function useLoad(load) {
  const [revision, setRevision] = useState(0);
  const [state, setState] = useState({ loading: true, data: null, error: "" });

  useEffect(() => {
    let active = true;
    setState({ loading: true, data: null, error: "" });
    load().then(
      (data) => { if (active) setState({ loading: false, data, error: "" }); },
      (error) => { if (active) setState({ loading: false, data: null, error: error.message }); },
    );
    return () => { active = false; };
  }, [load, revision]);

  return { ...state, refresh: () => setRevision((value) => value + 1) };
}
