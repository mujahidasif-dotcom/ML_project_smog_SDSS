import { useEffect, useState } from "react";
type D = any;
const fmt = (v: number, n = 0) =>
  v == null ? "—" : v.toLocaleString("en-US", { maximumFractionDigits: n });
export function useDistrict(day: string, weights: number[]) {
  const [state, set] = useState<D>(null);
  useEffect(() => {
    if (day === "pending" || day < "2026-10-01" || day > "2026-12-21") {
      set({ day, missing: true });
      return;
    }
    const abort = new AbortController();
    fetch("/api/district/" + day + "?weights=" + weights.join(","), {
      signal: abort.signal,
    })
      .then(async (r) => {
        if (r.status === 404) return { missing: true };
        if (!r.ok) throw Error();
        return r.json();
      })
      .then((response) => {
        if (!abort.signal.aborted) set({ day, ...response });
      })
      .catch(() => {
        if (!abort.signal.aborted) set({ day, failed: true });
      });
    return () => abort.abort();
  }, [day, weights]);
  return state?.day === day ? state : null;
}
export const ramps: D = {
  pred: [
    "Experimental PM2.5",
    "µg/m³",
    [0, 75, 150, 225, 300],
    ["#176a72", "#6db8a1", "#f5d87f", "#da774c", "#923149"],
  ],
  uncertainty: [
    "Interval width",
    "µg/m³",
    [0, 80, 160, 240, 320],
    ["#dcecea", "#95c4d5", "#7b9bd1", "#6967ab", "#492b78"],
  ],
  priority: [
    "Intervention priority",
    "points",
    [0, 25, 50, 75, 100],
    ["#dfece9", "#9dcac4", "#f5d786", "#d08253", "#94334b"],
  ],
  cams: [
    "CAMS Global · 0.4°",
    "µg/m³",
    [0, 75, 150, 225, 300],
    ["#176a72", "#6db8a1", "#f5d87f", "#da774c", "#923149"],
  ],
  coverage: [
    "Monitoring coverage",
    "",
    ["Within 3 km", "Monitoring gap"],
    ["#168875", "#d9c9a4"],
  ],
  status: [
    "Input availability",
    "",
    ["Missing", "Extrapolated", "Near training site"],
    ["#a6a8ae", "#d79c55", "#2c847d"],
  ],
  none: ["Station layers only", "", [], []],
};
export function styleLayer(mode: string) {
  const [, unit, stops, colors] = ramps[mode];
  if (mode === "none") return "transparent";
  if (mode === "coverage")
    return ["match", ["get", "kind"], "coverage", colors[0], colors[1]];
  if (mode === "status")
    return ["match", ["get", "status"], 2, colors[2], 1, colors[1], colors[0]];
  const prop = mode === "cams" ? "pm25" : mode;
  return [
    "case",
    ["==", ["get", prop], null],
    "#a6a8ae",
    [
      "interpolate",
      ["linear"],
      ["get", prop],
      ...stops.flatMap((k: number, i: number) => [k, colors[i]]),
    ],
  ];
}
export function Panel({ district: d, mode, change, opacity, alpha }: D) {
  if (!d?.grid)
    return (
      <p>
        {d?.missing
          ? "Station replay only. District forecasts start on October 1, 2026."
          : d?.failed
            ? "District data could not be loaded."
            : "Loading district layers…"}
      </p>
    );
  const [label, unit, stops, colors] = ramps[mode];
  return (
    <>
      <div className="fieldbar">
        <select
          aria-label="District layer"
          value={mode}
          onChange={(e) => change(e.target.value)}
        >
          {Object.keys(ramps).map((k) => (
            <option key={k} value={k} disabled={k === "cams" && !d.cams}>
              {ramps[k][0]}
              {k === "cams" && !d.cams ? " · unavailable" : ""}
            </option>
          ))}
        </select>
        <label>
          Opacity{" "}
          <input
            aria-label="Layer opacity"
            type="range"
            value={opacity}
            min="0"
            max="100"
            onChange={(e) => alpha(+e.target.value)}
          />
          {opacity}%
        </label>
      </div>
      {mode !== "none" && (
        <div className="sublegend">
          {unit ? (
            <>
              <div
                style={{
                  background: "linear-gradient(90deg," + colors.join(",") + ")",
                }}
                className="ramp"
              />
              <div className="ticks">
                {stops.map((v: number, i: number) => (
                  <span key={v}>
                    {v}
                    {i === stops.length - 1 ? "+ " + unit : ""}
                  </span>
                ))}
              </div>
            </>
          ) : (
            <div className="ticks">
              {stops.map((t: string, i: number) => (
                <span key={t}>
                  <i style={{ background: colors[i] }} />
                  {t}
                </span>
              ))}
            </div>
          )}
        </div>
      )}
      <small>
        {mode === "cams"
          ? "Regional model forecast captured before issue. Select a native cell."
          : mode === "coverage"
            ? d.summary.sites +
              " reporting sites · " +
              fmt(d.summary.area_pct, 1) +
              "% of district within 3 km of an eligible archive site."
            : mode === "status"
              ? "Extrapolation begins beyond 10 km from a training monitor. Proximity does not establish accuracy."
              : mode === "none"
                ? "Original station forecasts and planning areas."
                : "5 km planning cells · select a cell for details. Faded cells are over 10 km from training sites."}
      </small>
    </>
  );
}
export function RegionDecision({ district: d }: D) {
  if (!d?.grid) return null;
  const cells = d.grid.features
    .map((f: D) => f.properties)
    .filter((p: D) => p.inputs);
  const eligible = cells.filter((p: D) => p.pred > 150 && p.status === 2);
  const total = (field: string) =>
    eligible.reduce((v: number, c: D) => v + c[field], 0);
  const gaps = [...cells]
    .sort((a, b) => b.gap * b.people - a.gap * a.people)
    .slice(0, 4);
  return (
    <section className="panel">
      <div className="row">
        <h2>District planning scenario</h2>
        <span className="pill amber">Experimental</span>
      </div>
      <p>
        In cells above 150 µg/m³ within 10 km of training sites,{" "}
        {fmt(total("near_people"))} modeled residents, {total("near_schools")}{" "}
        schools and {total("near_hospitals")} hospitals fall within 3 km of
        reporting monitors. These are conditional screening counts. Personal
        exposure is unknown.
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Cell",
                "Adjusted",
                "Default",
                "µg/m³",
                "90% range",
                "Gap area",
                "Support",
              ].map((h) => (
                <th key={h}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {cells
              .sort((a: D, b: D) => b.priority - a.priority)
              .slice(0, 10)
              .map((p: D) => (
                <tr key={p.cell}>
                  <td>{p.cell}</td>
                  <td>{fmt(p.priority, 1)}</td>
                  <td>{fmt(p.baseline, 1)}</td>
                  <td>{fmt(p.pred, 1)}</td>
                  <td>
                    {fmt(p.lower)}–{fmt(p.upper)}
                  </td>
                  <td>{fmt(100 * p.gap)}%</td>
                  <td>
                    {p.status === 1 ? "Extrapolated" : "Near training site"}
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
      <p>
        Review monitoring in {gaps.map((p: D) => p.cell).join(", ")} first by
        population times uncovered area fraction. The sliders apply to district
        scores too. Uncertainty uses the larger of normalized interval width and
        gap fraction. Scores in extrapolated cells support measurement planning
        only.
      </p>
      <small>
        {d.summary.hot} potential high-pollution cells ·{" "}
        {cells.filter((p: D) => p.uncertainty > 150).length} with interval width
        above 150 µg/m³ · {d.summary.extrapolated} beyond 10 km of a training
        site
      </small>
    </section>
  );
}
export function Validation() {
  const [r, R] = useState<D>();
  useEffect(() => {
    fetch("/api/district/metrics")
      .then((x) => x.json())
      .then(R)
      .catch(() => R(null));
  }, []);
  if (!r?.summary?.length) return null;
  return (
    <section className="panel">
      <h2>District transfer · experimental</h2>
      <p>
        New sensor cohort from October 2026. Leave-one-station-out (LOSO) also
        excludes each site from model selection. These results are separate from
        the original station benchmark.
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Split",
                "Subset",
                "n",
                "MAE",
                "RMSE",
                "R²",
                "90% coverage",
              ].map((h) => (
                <th key={h}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {r.summary.map((a: D) => (
              <tr key={a.split + a.group}>
                {[
                  a.split,
                  a.group,
                  a.n,
                  fmt(a.mae, 2),
                  fmt(a.rmse, 2),
                  fmt(a.r2, 3),
                  fmt(a.coverage * 100, 1) + "%",
                ].map((v, i) => (
                  <td key={i}>{v}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        Within-day spatial R²{" "}
        {r.spatial.map((z: D) => z.split + " " + fmt(z.r2, 3)).join(" · ")}.
        This measures local differences after removing each day’s monitored-cell
        mean.
      </p>
    </section>
  );
}
export function Network() {
  const [sites, set] = useState<D[]>([]);
  useEffect(() => {
    fetch("/api/district/metrics")
      .then((x) => x.json())
      .then((r) => set(r.network))
      .catch(() => set([]));
  }, []);
  return (
    <section className="panel">
      <h2>District network · {sites.length} additional locations</h2>
      <p>
        Stationary AirVisual sensors via Hawanama and OpenAQ · CC BY 4.0. At
        least 18 reporting hours qualify a day. Forecast inputs include no
        station measurements.
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Site</th>
              <th>Daily files</th>
              <th>Usable days</th>
              <th>Last PKT</th>
              <th>Last µg/m³</th>
            </tr>
          </thead>
          <tbody>
            {sites.map((s) => (
              <tr key={s.station}>
                <td>
                  <a href={s.url} target="_blank" rel="noreferrer">
                    {s.name}
                  </a>
                </td>
                <td>{s.files}</td>
                <td>{s.days}</td>
                <td>{s.last}</td>
                <td>{fmt(s.latest, 1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
