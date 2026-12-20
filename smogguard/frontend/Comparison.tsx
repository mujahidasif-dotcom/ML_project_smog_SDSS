import { useEffect, useState } from "react";
import { ramps } from "./District";
type D = any;
ramps.pred[0] = "Selected · Hybrid E3";
for (const [k, label] of Object.entries({
  E1: "Original spatial ML · E1",
  E2: "Station IDW · E2",
  E3: "Hybrid comparison · E3",
}))
  ramps[k] = [label, ...ramps.pred.slice(1)];
export function useHybrid(base: D, day: string, weights: number[]) {
  const [value, set] = useState<D>(null);
  useEffect(() => {
    if (day < "2026-10-01" || day > "2026-12-21") return;
    const abort = new AbortController();
    fetch("/hybrid/" + day + ".geojson", { signal: abort.signal })
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then((grid) => set({ day, grid }))
      .catch(() => {
        if (!abort.signal.aborted) set({ day, failed: true });
      });
    return () => abort.abort();
  }, [day]);
  if (!base?.grid) return base;
  if (value?.day !== day) return null;
  if (value.failed) return { failed: true };
  const features = value.grid.features.map((f: D) => {
    const p = f.properties;
    const factors = [
      p.pred / 300,
      p.people / 500000,
      (p.schools + p.hospitals) / 75,
      Math.max(p.gap, p.uncertainty / 320),
    ];
    const score = (w: number[]) =>
      (100 *
        factors.reduce(
          (s, k, i) => s + Math.min(1, Math.max(0, k)) * w[i],
          0,
        )) /
      w.reduce((s, k) => s + k, 0);
    return {
      ...f,
      properties: {
        ...p,
        priority: score(weights),
        baseline: score([40, 30, 20, 10]),
      },
    };
  });
  return {
    ...base,
    grid: { type: "FeatureCollection", features },
    summary: {
      ...base.summary,
      hot: features.filter((f: D) => f.properties.pred > 150).length,
    },
    sites: base.sites.map((s: D) => ({
      ...s,
      pooled: value.grid.forecasts[s.station] ?? null,
    })),
  };
}
export function Comparison() {
  const [rows, set] = useState<D[]>([]);
  useEffect(() => {
    fetch("/hybrid/comparison.json")
      .then((r) => r.json())
      .then(set)
      .catch(() => set([]));
  }, []);
  return (
    <section className="panel">
      <h2>District comparison · development only</h2>
      <p>
        E1 uses spatial predictors. E2 averages nearby station forecasts by
        distance. Selected E3 adds half of their estimated correction to E1.
        Each comparison uses the same 3,322 station-days. Blocked folds exclude
        an entire 5 km cell. No new independent test was available.
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Validation",
                "Method",
                "R² ≥ 0.50",
                "MAE ≤ 38",
                "RMSE ≤ 55",
                "Local MAE",
                "Uniform baseline",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.split + r.model}>
                <td>{r.split}</td>
                <td>{r.model}</td>
                {[r.r2, r.mae, r.rmse].map((v, i) => (
                  <td key={i}>
                    {v.toFixed(i ? 2 : 3)} ·{" "}
                    {(i === 0 ? v >= 0.5 : v <= [0, 38, 55][i])
                      ? "Pass"
                      : "Fail"}
                  </td>
                ))}
                <td>{r.local.toFixed(2)}</td>
                <td>{r.zero.toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        The hybrid missed the R² target in unseen cells. It still struggles to
        distinguish nearby areas and underestimates extreme events. The earlier
        independent results below apply to E1.
      </p>
      <img
        src="/hybrid/validation.png"
        style={{ width: "100%" }}
        alt="Observed and predicted concentrations for the three methods in both development checks"
      />
    </section>
  );
}
