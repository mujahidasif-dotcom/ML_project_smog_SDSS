import { useEffect, useState, useRef } from "react";
import * as ml from "maplibre-gl";
import {
  Search,
  LocateFixed,
  ArrowRight,
  MapPin,
  Box,
  Square,
  Orbit,
  Bell,
  BellOff,
  TriangleAlert,
  ShieldCheck,
  X,
} from "lucide-react";
import { ramps } from "./District";
import "./public.css";
import "./majestic.css";
type D = any;
const bounds: D = [
  [73.98, 31.22],
  [74.62, 31.7],
];
const stations = [
  "GCU Lahore",
  "Barki",
  "Bahria Town",
  "DHA",
  "Johar Town",
  "Tajpura",
];
const HEIGHT_PER_UG = 22; // metres of tower per µg/m³
const number = (x: number) => Math.round(x);
export const shift = (date: string, n: number) =>
  new Date(Date.parse(date) + 86400000 * n).toISOString().slice(0, 10);
const today = new Intl.DateTimeFormat("sv-SE", {
  timeZone: "Asia/Karachi",
}).format(new Date());
export function QuickDates({ dates, setDay, day }: D) {
  return (
    <>
      {[today, shift(today, 1)].map((v, i) =>
        dates.includes(v) && v >= "2026-10-01" ? (
          <button key={v} aria-pressed={v === day} onClick={() => setDay(v)}>
            {i ? "Tomorrow" : "Today"}
          </button>
        ) : null,
      )}
    </>
  );
}

type Level = "severe" | "warning" | "watch" | "clear";
const alertCopy: Record<Level, { title: string; advice: string }> = {
  severe: {
    title: "Hazardous air expected",
    advice:
      "Stay indoors where you can, wear a fitted N95 or KN95 mask outside, run air purifiers, and keep children and older adults inside.",
  },
  warning: {
    title: "Unhealthy air expected",
    advice:
      "Limit long outdoor exercise, keep windows closed during peak hours, and wear a mask if you have asthma or heart conditions.",
  },
  watch: {
    title: "Moderate pollution in parts of the district",
    advice:
      "Most people are fine. Sensitive groups should reduce heavy outdoor activity in the warmer-colored areas.",
  },
  clear: {
    title: "No pollution alert for this date",
    advice: "Estimates stay below 75 µg/m³ across the district.",
  },
};

export function Overview({ district: d, detail, day }: D) {
  const [places, setPlaces] = useState<D[]>([]),
    [query, Q] = useState(""),
    [focus, F] = useState<D>(null),
    [ready, R] = useState(false),
    [error, E] = useState(false),
    [tilt, setTilt] = useState(true),
    [orbit, setOrbit] = useState(false),
    [dismissed, setDismissed] = useState<string>(""),
    [notify, setNotify] = useState(false);
  const el = useRef<HTMLDivElement>(null),
    ref = useRef<D>(null),
    lastNote = useRef("");
  useEffect(() => {
    fetch("/hybrid/places.json")
      .then((r) => r.json())
      .then(setPlaces)
      .catch(() => E(true));
  }, []);
  const list = places
    .filter((x) => x.name.toLowerCase().includes(query.trim().toLowerCase()))
    .slice(0, 6);
  const select = (p: D) => {
    F(p);
    Q("");
    ref.current?.easeTo({
      center: [p.lon, p.lat],
      zoom: Math.max(10, ref.current.getZoom()),
      duration: 450,
    });
  };
  useEffect(() => {
    let map: ml.Map;
    try {
      map = new ml.Map({
        container: el.current!,
        bounds,
        fitBoundsOptions: { padding: 22 },
        pitch: 55,
        bearing: -18,
        maxPitch: 70,
        attributionControl: false,
        style: {
          version: 8,
          sources: {},
          layers: [
            {
              id: "base",
              type: "background",
              paint: { "background-color": "#0b1f1d" },
            },
          ],
        },
      });
    } catch {
      E(true);
      return;
    }
    ref.current = map;
    map.addControl(new ml.NavigationControl({ showCompass: true }));
    map.on("load", () => {
      const ramp = [
        0,
        "#217a75",
        75,
        "#81c2a9",
        150,
        "#ffdb81",
        225,
        "#ed8953",
        300,
        "#9b304b",
      ];
      map.addSource("grid", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addSource("road", { type: "geojson", data: "/api/layers/roads" });
      map.addLayer({
        id: "surface",
        type: "fill",
        source: "grid",
        layout: { visibility: "none" },
        paint: {
          "fill-color": ["interpolate", ["linear"], ["get", "pred"], ...ramp],
          "fill-opacity": 0.91,
        },
      });
      map.addLayer({
        id: "edge",
        type: "line",
        source: "grid",
        paint: { "line-color": "#ffffff", "line-opacity": 0.3 },
      });
      map.addLayer({
        id: "streets",
        type: "line",
        source: "road",
        paint: {
          "line-color": "#9fd8c8",
          "line-opacity": 0.35,
          "line-width": ["interpolate", ["linear"], ["zoom"], 8, 0.5, 13, 2.5],
        },
      });
      map.addLayer({
        id: "towers",
        type: "fill-extrusion",
        source: "grid",
        paint: {
          "fill-extrusion-color": [
            "interpolate",
            ["linear"],
            ["coalesce", ["get", "pred"], 0],
            ...ramp,
          ],
          "fill-extrusion-height": [
            "*",
            ["coalesce", ["get", "pred"], 0],
            HEIGHT_PER_UG,
          ],
          "fill-extrusion-base": 0,
          "fill-extrusion-opacity": 0.93,
        },
      });
      map.addLayer({
        id: "activeTower",
        type: "fill-extrusion",
        source: "grid",
        filter: ["==", "cell", ""],
        paint: {
          "fill-extrusion-color": "#ffffff",
          "fill-extrusion-base": [
            "*",
            ["coalesce", ["get", "pred"], 0],
            HEIGHT_PER_UG,
          ],
          "fill-extrusion-height": [
            "+",
            ["*", ["coalesce", ["get", "pred"], 0], HEIGHT_PER_UG],
            700,
          ],
          "fill-extrusion-opacity": 0.9,
        },
      });
      map.addLayer({
        id: "active",
        type: "line",
        source: "grid",
        filter: ["==", "cell", ""],
        paint: { "line-width": 3, "line-color": "#ffffff" },
      });
      const pick = (e: D) => {
        const p = e.features[0].properties;
        F({
          name: "Selected area",
          cell: p.cell,
          lon: e.lngLat.lng,
          lat: e.lngLat.lat,
        });
        Q("");
      };
      map.on("click", "surface", pick);
      map.on("click", "towers", pick);
      map.getCanvas().style.cursor = "crosshair";
      R(true);
    });
    const resize = new ResizeObserver(() => map.resize());
    resize.observe(el.current!);
    return () => {
      resize.disconnect();
      map.remove();
    };
  }, []);
  useEffect(() => {
    if (ready)
      ref.current
        .getSource("grid")
        .setData(d?.grid || { type: "FeatureCollection", features: [] });
  }, [ready, d]);
  // 3D / 2D switch
  useEffect(() => {
    if (!ready) return;
    const map = ref.current;
    const vis = (id: string, on: boolean) =>
      map.setLayoutProperty(id, "visibility", on ? "visible" : "none");
    vis("towers", tilt);
    vis("activeTower", tilt);
    vis("surface", !tilt);
    map.easeTo({
      pitch: tilt ? 55 : 0,
      bearing: tilt ? -18 : 0,
      duration: 900,
    });
    if (!tilt) setOrbit(false);
  }, [ready, tilt]);
  // slow orbit around the skyline
  useEffect(() => {
    if (!ready || !orbit) return;
    let raf = 0,
      last = performance.now();
    const tick = (t: number) => {
      const map = ref.current;
      map.setBearing(map.getBearing() + (t - last) * 0.006);
      last = t;
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [ready, orbit]);
  const place = focus || places.find((x) => x.name.startsWith("Model Town A"));
  const features = d?.grid?.features || [];
  const p = features.find(
    (f: D) => f.properties.cell === place?.cell,
  )?.properties;
  useEffect(() => {
    if (!ready || !place) return;
    const map = ref.current;
    map.setFilter("active", ["==", "cell", place.cell]);
    map.setFilter("activeTower", ["==", "cell", place.cell]);
    const labels = stations
      .map((t) => places.find((x) => x.name.includes(t)))
      .filter((x) => x && x.cell !== place.cell);
    const pins = labels.map((x) => {
      const b = document.createElement("button");
      b.className = "areaLabel";
      b.innerText = x.name.includes("DHA")
        ? "DHA"
        : x.name.replace(" B LHE", "");
      b.onclick = (e) => {
        e.stopPropagation();
        select(x);
      };
      return new ml.Marker({ element: b }).setLngLat([x.lon, x.lat]).addTo(map);
    });
    pins.push(
      new ml.Marker({ color: "#ff5d73", scale: 0.85 })
        .setLngLat([place.lon, place.lat])
        .addTo(map),
    );
    return () => pins.forEach((m) => m.remove());
  }, [ready, place, places]);
  const nums = features
    .map((f: D) => f.properties.pred)
    .sort((a: number, b: number) => a - b);
  const pct = (p?.pred - nums[0]) / (nums.at(-1) - nums[0] || 1);
  const level = pct < 0.33 ? "Lower" : pct < 0.67 ? "Middle" : "Higher";

  // ---- district alert ----
  const peak: number = nums.length ? nums.at(-1) : 0;
  const severeCells = nums.filter((v: number) => v >= 225).length;
  const unhealthyCells = nums.filter((v: number) => v >= 150).length;
  const area = (threshold: number) => features.reduce((sum: number, f: D) =>
    sum + (f.properties.pred >= threshold ? f.properties.km2 : 0), 0);
  const share = nums.length ? (100 * area(150)) / area(0) : 0;
  const alertLevel: Level = !nums.length
    ? "clear"
    : peak >= 225
      ? "severe"
      : peak >= 150
        ? "warning"
        : peak >= 75
          ? "watch"
          : "clear";
  const peakCell = features.find((f: D) => f.properties.pred === peak);
  // Compare mapped places to the center of the clipped cell's bounds.
  const peakPlace = (() => {
    if (!peakCell || !places.length) return;
    const { type, coordinates } = peakCell.geometry;
    const points = coordinates.flat(type === "Polygon" ? 1 : 2);
    const box = new ml.LngLatBounds();
    for (const pt of points) box.extend(pt);
    const center = box.getCenter();
    const distance = (x: D) => center.distanceTo(new ml.LngLat(x.lon, x.lat));
    return places.reduce((a,b) => distance(a) <= distance(b) ? a : b);
  })();
  const alertKey = day + ":" + alertLevel;
  const copy = alertCopy[alertLevel];

  useEffect(() => {
    if (!notify || !nums.length) return;
    if (alertLevel !== "severe" && alertLevel !== "warning") return;
    if (lastNote.current === alertKey) return;
    if (typeof Notification === "undefined") return;
    if (Notification.permission !== "granted") return;
    lastNote.current = alertKey;
    new Notification("SMOGGUARD · " + copy.title, {
      body:
        "Forecast peak " +
        number(peak) +
        " µg/m³ for " +
        day +
        ". " +
        number(share) +
        "% of Lahore district is above 150 µg/m³.",
    });
  }, [notify, alertKey, nums.length]);
  const toggleNotify = async () => {
    if (notify) return setNotify(false);
    if (typeof Notification === "undefined") return;
    const perm =
      Notification.permission === "default"
        ? await Notification.requestPermission()
        : Notification.permission;
    if (perm === "granted") {
      lastNote.current = "";
      setNotify(true);
    }
  };

  return (
    <>
      {d?.grid && nums.length > 0 && dismissed !== alertKey && (
        <div
          className={"alertbar " + alertLevel}
          role={alertLevel === "severe" ? "alert" : "status"}
        >
          <span className="alertIcon" aria-hidden>
            {alertLevel === "clear" ? (
              <ShieldCheck size={22} />
            ) : (
              <TriangleAlert size={22} />
            )}
          </span>
          <div className="alertText">
            <b>{copy.title}</b>
            <span>
              {alertLevel === "clear"
                ? copy.advice
                : "Peak " +
                  number(peak) +
                  " µg/m³" +
                  (peakPlace
                    ? " · closest listed place " +
                      peakPlace.name.replace(/ [AB] LHE$/, "")
                    : "") +
                  ". " +
                  copy.advice}
            </span>
          </div>
          {alertLevel !== "clear" && (
            <div className="alertStats">
              <span>
                <b>{unhealthyCells}</b> cells at or above 150
              </span>
              <span>
                <b>{number(share)}%</b> of district
              </span>
              {severeCells > 0 && (
                <span>
                  <b>{severeCells}</b> at or above 225
                </span>
              )}
            </div>
          )}
          <div className="alertActions">
            {typeof Notification !== "undefined" &&
              (alertLevel === "severe" || alertLevel === "warning") && (
                <button aria-pressed={notify} onClick={toggleNotify}>
                  {notify ? <BellOff size={15} /> : <Bell size={15} />}
                  {notify ? "Alerts on" : "Notify me"}
                </button>
              )}
            <button
              aria-label="Dismiss alert"
              onClick={() => setDismissed(alertKey)}
            >
              <X size={15} />
            </button>
          </div>
        </div>
      )}
      <div className="atlas cosmic">
        <div className="finder">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (list.length) select(list[0]);
            }}
          >
            <Search size={19} />
            <input
              type="search"
              placeholder="Search a Lahore location"
              aria-label="Search locations"
              value={query}
              onChange={(e) => Q(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Escape") Q("");
              }}
            />
          </form>
          {query && (
            <div className="suggestions">
              {list.map((x) => (
                <button key={x.station} onClick={() => select(x)}>
                  {x.name}
                </button>
              ))}
              {!list.length && (
                <p>
                  No match in the 52 mapped places. Select an area on the map.
                </p>
              )}
            </div>
          )}
        </div>
        <div className="publicMap">
          <div ref={el} />
          <div className="modes">
            <button
              aria-pressed={tilt}
              aria-label={tilt ? "Switch to flat map" : "Switch to 3D skyline"}
              onClick={() => setTilt(!tilt)}
            >
              {tilt ? <Box size={16} /> : <Square size={16} />}
              {tilt ? "3D" : "2D"}
            </button>
            <button
              aria-pressed={orbit}
              disabled={!tilt}
              aria-label="Orbit the skyline"
              onClick={() => setOrbit(!orbit)}
            >
              <Orbit size={16} />
              Orbit
            </button>
          </div>
          <button
            className="locate"
            aria-label="Show whole district"
            onClick={() => {
              setOrbit(false);
              ref.current?.fitBounds(bounds, {
                padding: 22,
                pitch: tilt ? 55 : 0,
                bearing: tilt ? -18 : 0,
              });
            }}
          >
            <LocateFixed size={18} />
          </button>
          <small className="credit">
            © OpenStreetMap contributors · geoBoundaries
          </small>
          {error && (
            <p className="overlay">
              Map or location search unavailable. Try the detailed map.
            </p>
          )}
        </div>
        <div className="scale">
          <b>24-hour PM2.5 · µg/m³{tilt ? " · tower height = level" : ""}</b>
          <div>
            <div
              className="ramp"
              style={{
                background:
                  "linear-gradient(90deg,#217a75,#81c2a9,#ffdb81,#ed8953,#9b304b)",
              }}
            />
            <div className="ticks">
              {ramps.pred[2].map((x: number) => (
                <span key={x}>
                  {x}
                  {x === 300 ? "+" : ""}
                </span>
              ))}
            </div>
          </div>
        </div>
        <aside>
          {p ? (
            <>
              <small className="eyebrow">
                <MapPin size={15} /> SELECTED AREA
              </small>
              <h2>{place.name.replace(" A LHE", "").replace(" B LHE", "")}</h2>
              <div className="reading">
                {number(p.pred)} <span>µg/m³</span>
              </div>
              <b
                className="tier"
                style={{
                  borderColor:
                    p.pred >= 225
                      ? "#ff6b81"
                      : p.pred >= 150
                        ? "#ff9a4d"
                        : "#3fd1b4",
                }}
              >
                {level} {level === "Middle" ? "part of the" : "end of the"}{" "}
                district range
              </b>
              {p.pred >= 150 && (
                <div
                  className={"areaalert " + (p.pred >= 225 ? "severe" : "warning")}
                >
                  <TriangleAlert size={16} />
                  <span>
                    {p.pred >= 225
                      ? "Hazardous here. Avoid outdoor activity and wear an N95 if you must go out."
                      : "Unhealthy here. Sensitive groups should stay indoors."}
                  </span>
                </div>
              )}
              <p>
                Across Lahore, estimates range from{" "}
                <strong>
                  {number(nums[0])} to {number(nums.at(-1))} µg/m³
                </strong>
                . Warmer colors indicate more fine particles. Lower levels can
                still be unhealthy.
              </p>
              <div className="rangebox">
                <b>Experimental estimate</b>
                <p>
                  Estimated range {number(p.lower)}–{number(p.upper)} µg/m³.{" "}
                  {p.status === 1 || !p.anchors
                    ? "Few nearby monitors make this estimate less certain. "
                    : ""}
                  Local differences are uncertain and severe peaks may be
                  missed.
                </p>
              </div>
              <p className="fine">
                Forecast for {day} from midnight PKT. Ground data through{" "}
                {shift(day, -5)}. Each area is about 5 km across.
              </p>
              <button className="cta" onClick={detail}>
                Explore forecast layers <ArrowRight size={16} />
              </button>
            </>
          ) : (
            <p>
              {d?.failed || d?.missing
                ? "District forecast unavailable for this date."
                : "Loading forecast…"}
            </p>
          )}
        </aside>
      </div>
    </>
  );
}


