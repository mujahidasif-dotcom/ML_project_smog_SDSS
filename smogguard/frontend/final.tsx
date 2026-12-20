import { Overview, QuickDates } from "./Overview";
import { Comparison, useHybrid } from "./Comparison";
import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Wind,
  MapPinned,
  SlidersHorizontal,
  ChartNoAxesCombined,
  Database,
  ScanSearch,
  CalendarDays,
  ChevronRight,
  TriangleAlert,
  ArrowUpRight,
} from "lucide-react";
import { MapPanel } from "./Detailed";
import "./style.css";
import { useDistrict, RegionDecision, Validation, Network } from "./District";
type D = any;
const tabs = [
  "Forecast map",
  "Decision support",
  "Model performance",
  "Explainable AI",
  "Data explorer",
];
const icons = [
  MapPinned,
  SlidersHorizontal,
  ChartNoAxesCombined,
  ScanSearch,
  Database,
];
const fmt = (n: D, d = 0) =>
  n == null
    ? "—"
    : Number(n).toLocaleString("en-US", { maximumFractionDigits: d });
const pct = (n: number) => fmt(n * 100, 1) + "%";
const get = async (path: string) => {
  let r = await fetch("/api/" + path);
  if (!r.ok) throw Error("Data request failed");
  return r.json();
};
function Table({ data, cols }: D) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {Object.keys(cols).map((k) => (
              <th key={k}>{cols[k]}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.map((r: D, i: number) => (
            <tr key={i}>
              {Object.keys(cols).map((k) => (
                <td key={k}>
                  {typeof r[k] === "number"
                    ? fmt(r[k], 3)
                    : String(r[k] ?? "—")}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
function Bars({ rows }: D) {
  const max = Math.max(...rows.map((r: D) => Math.abs(r[1])));
  return rows.map(([k, v]: D) => (
    <div className="bar" key={k}>
      <span>{k.replaceAll("_", " ")}</span>
      <div>
        <i
          style={{
            width: (Math.abs(v) / max) * 100 + "%",
            background: v < 0 ? "#c47a39" : "#148877",
          }}
        />
      </div>
      <b>{fmt(v, 2)}</b>
    </div>
  ));
}
function Trend({ s }: D) {
  const a = s.trend,
    max = Math.max(150, ...a.flatMap((r: D) => [r.y, r.pred]));
  const x = (r: D) =>
    32 +
    330 *
      (1 - (Date.parse(a.at(-1).date) - Date.parse(r.date)) / 86400000 / 30);
  const y = (v: number) => 104 - (v * 94) / max;
  return (
    <>
      <svg
        viewBox="0 0 380 124"
        role="img"
        aria-label="30 day history of forecasts and available observations"
      >
        {[0, 150].map((n) => (
          <g key={n}>
            <line
              x1="32"
              y1={y(n)}
              x2="370"
              y2={y(n)}
              stroke="#ccd5cf"
              strokeDasharray="4 3"
            />
            <text x="1" y={y(n) + 3}>
              {n}
            </text>
          </g>
        ))}
        {a.map((r: D) => (
          <g key={r.date}>
            <title>
              {r.date.slice(0, 10)} forecast {fmt(r.pred, 1)}, observed{" "}
              {fmt(r.y, 1)}
            </title>
            <circle cx={x(r)} cy={y(r.pred)} r="3.4" fill="#008570" />
            {r.y != null && (
              <circle cx={x(r)} cy={y(r.y)} r="2.5" fill="#28394c" />
            )}
          </g>
        ))}
        <text x="32" y="121">
          30 days ago
        </text>
        <text x="306" y="121">
          Issue day
        </text>
      </svg>
      <small>
        ● Forecast　 <b>● Measured daily mean</b>　·　µg/m³
      </small>
    </>
  );
}
function App() {
  const [o, setO] = useState<D>(),
    [day, setDay] = useState(""),
    [d, setD] = useState<D>(),
    [tab, T] = useState(-1),
    [id, choose] = useState(0),
    [w, W] = useState([40, 30, 20, 10]),
    [error, E] = useState("");
  useEffect(() => {
    get("overview")
      .then((x) => {
        setO(x);
        setDay(x.dates.at(-1));
      })
      .catch((e) => E(e.message));
  }, []);
  useEffect(() => {
    let active = true;
    if (day)
      get("forecast/" + day + "?weights=" + w.join(","))
        .then((x) => {
          if (active) setD(x);
        })
        .catch((e) => E(e.message));
    return () => {
      active = false;
    };
  }, [day, w]);
  const base = useDistrict(day || "pending", w);
  const district = useHybrid(base, day, w);
  if (error || !d)
    return <main>{error || "Loading Lahore observations…"}</main>;
  const s = d.sites.find((z: D) => z.station === id) || d.sites[0],
    m = o.metrics;

  const cards = (a: D[]) => (
    <div className="cards">
      {a.map(([k, v, t]) => (
        <article key={k}>
          <small>{k}</small>
          <strong>{v}</strong>
          <span>{t}</span>
        </article>
      ))}
    </div>
  );
  return (
    <>
      <header>
        <div className="wrap">
          <div className="brand">
            <Wind size={29} />
            SMOG<span>GUARD</span>
          </div>
          <nav>
            <button
              className={tab === -1 ? "active" : ""}
              onClick={() => {
                if (day < "2026-10-01") setDay(o.dates.at(-1));
                T(-1);
              }}
            >
              Overview
            </button>
            {tabs.map((t, i) => {
              let Icon = icons[i];
              return (
                <button
                  key={t}
                  className={tab === i ? "active" : ""}
                  onClick={() => T(i)}
                >
                  <Icon size={16} />
                  {t}
                </button>
              );
            })}
          </nav>
          <small>LAHORE · PK</small>
        </div>
      </header>
      <main>
        <div className="title row">
          <div>
            <small>LAHORE DISTRICT　 /　 PAKISTAN</small>
            <h1>
              {[
                "Air quality forecast",
                "Intervention priorities",
                "Independent evaluation",
                "Forecast drivers",
                "Data & monitoring",
              ][tab] || "Air quality forecast"}
            </h1>
          </div>
          <div className="publicDate">
            {tab === -1 && (
              <QuickDates day={day} dates={o.dates} setDay={setDay} />
            )}
            <div className="date">
              <CalendarDays size={17} />
              <select
                value={day}
                aria-label="Issue date"
                onChange={(e) => setDay(e.target.value)}
              >
                {[...o.dates]
                  .filter((q) => tab !== -1 || q >= "2026-10-01")
                  .reverse()
                  .map((q: string) => (
                    <option key={q}>{q}</option>
                  ))}
              </select>
              <b>00:00 PKT</b>
            </div>
          </div>
        </div>
        {tab === -1 && (
          <Overview district={district} day={day} detail={() => T(0)} />
        )}
        {[0, 1, 3].includes(tab) && (
          <div className="stationbar">
            {d.sites.map((a: D) => (
              <button
                key={a.station}
                aria-pressed={a === s}
                onClick={() => choose(a.station)}
              >
                {a.name}
              </button>
            ))}
            <small>
              24 h from nominal issue · {d.sites.length} of {o.stations.length}{" "}
              eligible for the original station models
            </small>
          </div>
        )}
        {tab === 0 && (
          <>
            {cards([
              ["24 h PM2.5", fmt(s.pred, 1) + " µg/m³", s.name],
              ["Event probability", pct(s.score), "Daily mean above 150 µg/m³"],
              [
                "90% interval",
                fmt(s.lower) + " – " + fmt(s.upper),
                "Empirical range · µg/m³",
              ],
              [
                "Latest ground reading",
                fmt(s.latest, 1) + " µg/m³",
                s.last.slice(0, 16) + " PKT · archive",
              ],
            ])}
            <div className="grid">
              <MapPanel
                district={district}
                sites={d.sites}
                selected={s}
                day={d}
                choose={choose}
                stations={o.stations}
              />
              <section className="panel">
                <div className="row">
                  <h2>{s.name}</h2>
                  <span className={"pill " + (s.alert ? "amber" : "")}>
                    {s.alert ? "Event warning" : "Below alert cutoff"}
                  </span>
                </div>
                <p>
                  Alert cutoff {pct(o.cutoff)}. A lower score does not imply
                  safe air.
                </p>
                {s.station === 6135351 && (
                  <small>
                    External site · {pct(o.external.precision)} event precision
                    in the separate check
                  </small>
                )}
                <Trend s={s} />
                <div className="details">
                  <span>
                    Last usable mean · D−5<b>{fmt(s.pm_d5, 1)} µg/m³</b>
                  </span>
                  <span>
                    Observed on issue day
                    <b>
                      {fmt(s.y, 1)} {s.y != null ? "µg/m³" : ""}
                    </b>
                  </span>
                  <span>
                    GFS wind forecast<b>{fmt(s.gfs_wind_speed_10m, 1)} km/h</b>
                  </span>
                  <span>
                    GFS temperature<b>{fmt(s.gfs_temperature_2m, 1)} °C</b>
                  </span>
                </div>
                {district?.grid && (
                  <div className="notice">
                    <b>Experimental district estimates</b>
                    <p>
                      Testing found little skill in ranking cells on the same
                      day. Use this map to plan measurements. The model
                      substantially underestimates extreme events.
                    </p>
                    <small>
                      {district.summary.sites} reporting sites ·{" "}
                      {fmt(district.summary.area_pct, 1)}% within 3 km ·{" "}
                      {district.summary.extrapolated} extrapolated cells
                    </small>
                  </div>
                )}
                <button className="cta" onClick={() => T(1)}>
                  Review priorities <ChevronRight size={17} />
                </button>
              </section>
            </div>
            <p className="note">
              <TriangleAlert size={16} /> Archive replay and provisional
              outlook. The original models require an eligible D−5 ground mean.
              The hybrid uses released station history. Latest readings reflect
              the full download, including observations after historical issue
              dates. Event magnitudes above 300 µg/m³ were underestimated by{" "}
              {fmt(o.groups[1].mae, 1)} µg/m³ on average.
            </p>
          </>
        )}
        {tab === 1 && (
          <>
            {cards([
              [
                "Outside original station zones",
                fmt(d.gap_pct, 1) + "%",
                "District area",
              ],
              [
                "Outside original zones",
                fmt(d.gap_population),
                "WorldPop 2020 estimate",
              ],
              [
                "Within selected zone",
                fmt(s.population),
                "Residents near station",
              ],
              [
                "Mapped facilities",
                s.schools + s.hospitals,
                s.schools + " schools · " + s.hospitals + " hospitals",
              ],
            ])}
            <div className="grid">
              <section className="panel">
                <h2>Original station ranking</h2>
                <p>
                  Scores use the four weighted factors. Compare against the
                  default scenario.
                </p>
                <Table
                  data={d.sites}
                  cols={{
                    name: "Station",
                    priority: "Adjusted",
                    default: "Default",
                    population: "Residents",
                    schools: "Schools",
                    hospitals: "Hospitals",
                  }}
                />
                <h3>{s.name} · recommended review</h3>
                {s.advice.map((v: string) => (
                  <p key={v}>→ {v}</p>
                ))}
                <p>
                  Nearest major road {fmt(s.arterial_m)} m · Industrial land{" "}
                  {fmt(s.industrial_m)} m away · Built-up share {pct(s.built)}
                </p>
                <details>
                  <summary>
                    View mapped facilities ({s.facilities.length})
                  </summary>
                  <Table
                    data={s.facilities}
                    cols={{ kind: "Type", name: "Facility" }}
                  />
                </details>
              </section>
              <section className="panel">
                <div className="row">
                  <h2>Scenario weights</h2>
                  <button onClick={() => W([40, 30, 20, 10])}>Reset</button>
                </div>
                {[
                  "Pollution severity",
                  "Population",
                  "Sensitive facilities",
                  "Monitoring uncertainty",
                ].map((k, i) => (
                  <label className="slider" key={k}>
                    {k}
                    <b>{pct(w[i] / w.reduce((a, b) => a + b))}</b>
                    <input
                      type="range"
                      min="0"
                      max="100"
                      value={w[i]}
                      onChange={(e) => {
                        let a = [...w];
                        a[i] = +e.target.value;
                        if (a.some(Boolean)) W(a);
                      }}
                    />
                  </label>
                ))}
                <p>
                  Weights are normalized. Uncertainty uses interval width as a
                  proxy. Counts indicate proximity within 3 km, without
                  assigning exposure to individuals.
                </p>
              </section>
            </div>
            <RegionDecision district={district} />
            {district?.grid && (
              <section className="panel">
                <h2>Potential source context</h2>
                <p>
                  Review roads, industrial land and upwind fire activity
                  alongside monitoring gaps. These indicators cannot establish
                  the source of pollution. Decision weights are planning
                  assumptions.
                </p>
                <Table
                  data={district.grid.features
                    .map((f: D) => f.properties)
                    .sort((a: D, b: D) => b.priority - a.priority)
                    .slice(0, 5)}
                  cols={{
                    cell: "Priority area",
                    road_density: "Road km/km²",
                    industrial_km: "Industry km",
                    upwind_frp: "Upwind FRP · MW",
                  }}
                />
              </section>
            )}
            <section className="panel">
              <h2>Original network gaps</h2>
              <p>
                Consider siting checks at these populated grid centers. Ranking
                multiplies population by distance to the nearest eligible site,
                capped at 15 km.
              </p>
              <Table
                data={d.suggestions}
                cols={{
                  lat: "Latitude",
                  lon: "Longitude",
                  population: "Residents per cell",
                  km: "Nearest site (km)",
                }}
              />
            </section>
          </>
        )}
        {tab === 2 && (
          <>
            <Comparison />
            <Validation />
            {cards([
              [
                "Test station-days",
                m.n,
                m.events + " events · " + pct(m.prevalence),
              ],
              [
                "MAE",
                fmt(m.mae, 2),
                "µg/m³ · " + pct(m.skill) + " improvement",
              ],
              ["Recall", pct(m.recall), m.confusion[1][0] + " missed events"],
              [
                "Interval coverage",
                pct(m.coverage),
                "Mean width " + fmt(m.width, 1) + " µg/m³",
              ],
            ])}
            <div className="grid">
              <section className="panel">
                <h2>Locked station targets</h2>
                <Table
                  data={o.targets.map((r: D) => ({
                    ...r,
                    status: r.passed ? "Pass" : "Fail",
                  }))}
                  cols={{
                    metric: "Metric",
                    value: "Result",
                    minimum: "Minimum",
                    desired: "Desired",
                    status: "Status",
                  }}
                />
              </section>
              <section className="panel">
                <h2>CatBoost · event classification</h2>
                <p>
                  Rows are observed outcomes. Columns show the classifier
                  decision.
                </p>
                <Table
                  data={m.confusion.map((r: D, i: number) => ({
                    truth: i ? "Event" : "Non-event",
                    no: r[0],
                    yes: r[1],
                  }))}
                  cols={{ truth: "Observed", no: "Non-event", yes: "Event" }}
                />
                <p>
                  Regression-derived F1 {fmt(m.derived.f1, 3)} · dedicated
                  classifier F1 {fmt(m.f1, 3)} · PR-AUC {fmt(m.pr_auc, 3)}
                </p>
                <h3>{o.gpu.gpu}</h3>
                <p>
                  CUDA {o.gpu.cuda} · {fmt(o.gpu.vram / 1048576)} MiB VRAM
                </p>
                <Table
                  data={["XGBoost", "CatBoost", "LSTM", "GRU", "TCN"].map(
                    (k) => ({ k, t: o.seconds[k] }),
                  )}
                  cols={{ k: "All logged runs", t: "Seconds" }}
                />
              </section>
            </div>
            <section className="panel">
              <h2>Separate transfer check · GCU Lahore</h2>
              <p>
                The frozen models were applied to a newly discovered station.
                These {o.external.n} station-days are excluded from the primary
                test. MAE {fmt(o.external.mae, 2)} µg/m³ · R²{" "}
                {fmt(o.external.r2, 3)} · precision {pct(o.external.precision)}{" "}
                · recall {pct(o.external.recall)}.
              </p>
              <h2>Test breakdown</h2>
              <Table
                data={o.groups}
                cols={{
                  group: "Group",
                  n: "Count",
                  events: "Events",
                  mae: "MAE",
                  rmse: "RMSE",
                  r2: "R²",
                  bias: "Bias",
                  recall: "Recall",
                }}
              />
            </section>
            <section className="panel">
              <h2>Development ablation</h2>
              <p>
                * Skips missing satellite stages. E3 and later use retrospective
                fire data.
              </p>
              <Table
                data={o.ablation}
                cols={{
                  stage: "Stage",
                  status: "Availability",
                  n: "Rows",
                  mae: "MAE",
                  rmse: "RMSE",
                  r2: "R²",
                }}
              />
            </section>
            <section className="panel">
              <h2>Expanding-window validation</h2>
              <Table
                data={o.validation}
                cols={{
                  candidate: "Candidate",
                  mae: "MAE",
                  rmse: "RMSE",
                  recall: "Recall",
                  precision: "Precision",
                  f1: "F1",
                  roc_auc: "ROC-AUC",
                }}
              />
            </section>
          </>
        )}
        {tab === 3 && (
          <>
            <div className="grid">
              <section className="panel">
                <h2>
                  {s.name} · {fmt(s.pred, 1)} µg/m³
                </h2>
                <p>
                  Largest signed contributions from a baseline of{" "}
                  {fmt(o.base, 1)} µg/m³
                </p>
                <Bars rows={Object.entries(s.explain)} />
              </section>
              <section className="panel">
                <h2>Global importance</h2>
                <p>
                  These explanations apply to the frozen station forecast. Its
                  empirical ranges widen at high concentrations. The hybrid may
                  miss severe peaks.
                </p>
                <p>Mean absolute contributions on the held-out station-days</p>
                <Bars
                  rows={o.importance
                    .slice(0, 8)
                    .map((r: D) => [r[""], r.importance])}
                />
              </section>
            </div>
            <p>
              Archived GFS wind {fmt(s.gfs_wind_speed_10m, 1)} km/h · ERA5
              boundary layer D−8 {fmt(s.era5_boundary_layer_height)} m ·{" "}
              {s.upwind == null
                ? "No matched regional fire window"
                : s.upwind + " upwind detections within 200 km (context only)"}
            </p>
            <p>
              Weighted TreeSHAP and linear contributions describe model
              associations. They cannot identify the emission source of an
              event.
            </p>
          </>
        )}
        {tab === 4 && (
          <>
            <section className="panel">
              <h2>Forecast data and limitations</h2>
              <p>
                5 km planning grid · GFS weather around 13 km · CAMS 0.4° ·
                WorldCover 10 m · WorldPop around 1 km. The original spatial
                background uses no ground readings. Hybrid estimates add station
                forecasts using released history. Punjab EPA hourly data,
                satellite retrievals and historical CAMS forecast vintages
                remain unavailable.
              </p>
              <a href="/hybrid/eligibility.csv">
                All 52 locations, counts, gaps and December 21 eligibility
              </a>
            </section>
            <Network />
            <section className="panel">
              <h2>{fmt(o.files)} original station files</h2>
              <p>Missing hours within each station’s reporting period</p>
              <Bars
                rows={o.stations.map((r: D) => [
                  r.name + " (%)",
                  r.missing_pct,
                ])}
              />
              <Table
                data={o.stations}
                cols={{
                  name: "Station",
                  station: "ID",
                  instrument: "Instrument",
                  first: "First PKT",
                  last: "Last PKT",
                  valid: "Readings",
                  days: "Days",
                  license: "License",
                }}
              />
            </section>
            <section className="panel">
              <h2>Station study inventory</h2>
              <p>
                Most recent regional retrieval{" "}
                {o.retrieved.slice(0, 16).replace("T", " ")} UTC. Ground archive
                freshness varies by station.
              </p>
              {o.sources.map(([n, t, u, l]: string[]) => (
                <div className="source" key={n}>
                  <a href={u} target="_blank" rel="noreferrer">
                    {n} <ArrowUpRight size={14} />
                  </a>
                  <div>
                    {t}
                    <p>{l}</p>
                  </div>
                </div>
              ))}
            </section>
          </>
        )}
        <footer>
          {tab === -1 ? (
            "Lahore · Experimental forecast · OpenAQ and Hawanama · Open-Meteo"
          ) : (
            <>
              SMOGGUARD · Asia/Karachi · Monitoring areas are planning
              assumptions. District estimates are experimental.
            </>
          )}
        </footer>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
