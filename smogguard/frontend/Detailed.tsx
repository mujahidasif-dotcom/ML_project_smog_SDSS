import { useState, useRef, useEffect } from "react";
import * as maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { Layers, LocateFixed, Flame } from "lucide-react";
import worker from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
maplibregl.setWorkerUrl(worker);
import { Panel, styleLayer } from "./District";
type D = any;
const bounds: D = [
  [73.98, 31.22],
  [74.62, 31.7],
];
export function MapPanel({
  sites,
  selected,
  choose,
  day,
  stations,
  district,
}: D) {
  const el = useRef<HTMLDivElement>(null),
    map = useRef<D>(null);
  const [choice, change] = useState("pred");
  const [opacity, alpha] = useState(77);
  const mode = !district?.grid
    ? "none"
    : choice === "cams" && !district.cams
      ? "pred"
      : choice;
  const [pooled, showPooled] = useState(false);
  const [actual, toggleActual] = useState(false);
  const [ready, set] = useState(false),
    [error, fail] = useState(false);
  const [layers, show] = useState<Record<string, boolean>>({
    Roads: true,
    Facilities: false,
    Land: true,
    Gaps: true,
    Monitors: true,
    Fires: false,
  });
  useEffect(() => {
    let m: D;
    try {
      m = new maplibregl.Map({
        container: el.current!,
        style: {
          version: 8,
          sources: {},
          layers: [
            {
              id: "base",
              type: "background",
              paint: { "background-color": "#edf1e9" },
            },
          ],
        },
        bounds,
        fitBoundsOptions: { padding: 25 },
        attributionControl: false,
      });
    } catch {
      fail(true);
      return;
    }
    map.current = m;
    m.addControl(
      new maplibregl.NavigationControl({ showCompass: false }),
      "top-right",
    );
    m.on("load", () => {
      const add = (id: string, src: D, type: string, paint: D) => {
        m.addSource(id, {
          type: "geojson",
          data: typeof src === "string" ? "/api/layers/" + src : src,
        });
        m.addLayer({ id, type, source: id, paint });
      };
      const empty = { type: "FeatureCollection", features: [] };
      add("Gaps", "district", "fill", {
        "fill-color": "#cadad3",
        "fill-opacity": 0.85,
      });
      add("Land", "land", "fill", {
        "fill-color": [
          "match",
          ["get", "kind"],
          "industrial",
          "#b3a3b9",
          "#f3f4ee",
        ],
        "fill-opacity": 0.82,
      });
      add("surface", empty, "fill", {
        "fill-color": "#217761",
        "fill-opacity": 0.77,
      });
      add("mesh", empty, "line", {
        "line-color": "#536762",
        "line-width": 0.7,
        "line-opacity": 0.5,
      });
      add("Roads", "roads", "line", {
        "line-color": "#fafbf7",
        "line-width": ["interpolate", ["linear"], ["zoom"], 9, 1, 13, 3.5],
      });
      add("outline", "district", "line", {
        "line-color": "#628e83",
        "line-width": 1.6,
        "line-dasharray": [4, 2],
      });
      add("zones", empty, "fill", {
        "fill-color": "#00a58c",
        "fill-opacity": 0.26,
      });
      add("rings", empty, "line", {
        "line-color": "#077966",
        "line-width": 1.7,
      });
      add("Facilities", "facilities", "circle", {
        "circle-radius": 3.5,
        "circle-color": [
          "match",
          ["get", "kind"],
          "hospital",
          "#764ca3",
          "#206c9a",
        ],
        "circle-stroke-width": 1,
        "circle-stroke-color": "white",
      });
      add("Fires", empty, "circle", {
        "circle-radius": 4,
        "circle-color": "#ea6b32",
        "circle-opacity": 0.78,
      });
      m.on("click", "Facilities", (e: D) => {
        let f = e.features[0];
        new maplibregl.Popup()
          .setLngLat(e.lngLat)
          .setText((f.properties.name || "Unnamed") + " · " + f.properties.kind)
          .addTo(m);
      });
      add("Monitors", empty, "circle", {
        "circle-radius": ["interpolate", ["linear"], ["zoom"], 8, 3, 12, 6],
        "circle-color": "#193967",
        "circle-stroke-width": 1.3,
        "circle-stroke-color": "#fff",
      });
      set(true);
    });
    const resize = new ResizeObserver(() => m.resize());
    resize.observe(el.current!);
    return () => {
      resize.disconnect();
      m.remove();
    };
  }, []);
  useEffect(() => {
    if (!ready) return;
    let m = map.current;
    for (let k in layers)
      m.setLayoutProperty(k, "visibility", layers[k] ? "visible" : "none");
    const data = (features: D[]) => ({ type: "FeatureCollection", features });
    const point = (x: number, y: number) => ({
      type: "Feature",
      properties: {},
      geometry: { type: "Point", coordinates: [x, y] },
    });
    for (let id of ["zones", "rings"])
      m.getSource(id).setData(
        data(
          sites.map((s: D) => ({
            type: "Feature",
            geometry: s.geometry,
            properties: {},
          })),
        ),
      );
    m.getSource("Fires").setData(
      data(day.fires.map((f: D) => point(f.longitude, f.latitude))),
    );
    const markers = (layers.Monitors ? stations : []).map((s: D) => {
      let active = sites.find((q: D) => q.station === s.station),
        b = document.createElement("button");
      b.className =
        "pin " +
        (!active ? "off" : active.alert ? "warn" : "") +
        (selected.station === s.station ? " picked" : "");
      b.innerText = active
        ? actual
          ? active.y == null
            ? "–"
            : String(Math.round(active.y))
          : String(Math.round(active.pred))
        : "";
      b.title =
        s.name +
        (active
          ? " · " +
            (actual ? "observed " : "forecast ") +
            b.innerText +
            " µg/m³ · interval " +
            Math.round(active.lower) +
            " to " +
            Math.round(active.upper)
          : " · no eligible forecast");
      b.ariaLabel = b.title;
      if (active) b.onclick = () => choose(s.station);
      else b.disabled = true;
      return new maplibregl.Marker({ element: b })
        .setLngLat([s.lon, s.lat])
        .addTo(m);
    });
    return () => markers.forEach((m: D) => m.remove());
  }, [ready, selected, day, layers, actual]);
  useEffect(() => {
    if (!ready) return;
    let m = map.current;
    const empty = { type: "FeatureCollection", features: [] };
    const data =
      mode === "none"
        ? empty
        : mode === "cams"
          ? district.cams
          : mode === "coverage"
            ? district.areas
            : district.grid;
    for (const layer of ["surface", "mesh"]) m.getSource(layer).setData(data);
    m.setPaintProperty("surface", "fill-color", styleLayer(mode));
    m.setPaintProperty(
      "surface",
      "fill-opacity",
      ["pred", "E1", "E2", "E3", "uncertainty", "priority"].includes(mode)
        ? ["case", ["==", ["get", "status"], 1], opacity / 235, opacity / 100]
        : opacity / 100,
    );
    m.setPaintProperty("mesh", "line-opacity", opacity / 160);
    for (const layer of ["zones", "rings"])
      m.setLayoutProperty(
        layer,
        "visibility",
        mode === "none" ? "visible" : "none",
      );
    const monitors = (mode === "none" ? [] : district?.sites || []).filter(
      (r: D) =>
        pooled ? r.pooled != null : actual ? r.actual != null : r.prior != null,
    );
    m.setPaintProperty(
      "Monitors",
      "circle-color",
      pooled ? "#008670" : "#193967",
    );
    m.getSource("Monitors").setData({
      type: "FeatureCollection",
      features: monitors.map((r: D) => ({
        type: "Feature",
        properties: r,
        geometry: { type: "Point", coordinates: [r.lon, r.lat] },
      })),
    });
    let popup: D;
    const click = (e: D) => {
      const list = m.queryRenderedFeatures(e.point, {
        layers: ["surface", "Monitors", "Facilities"],
      });
      if (!list.length || list[0].layer.id === "Facilities") return;
      const f = list[0],
        p = f.properties;
      const fmt = (n: number) => (Number.isFinite(n) ? n.toFixed(1) : "—");
      const box = document.createElement("div");
      box.className = "cellinfo";
      const line = (t: string, b = false) => {
        const item = document.createElement(b ? "strong" : "div");
        item.textContent = t;
        box.append(item);
      };
      if (f.layer.id === "Monitors") {
        line(p.name, true);
        line(
          (actual ? "Observed on issue day " : "Measured mean · D−5 ") +
            fmt(actual ? p.actual : p.prior) +
            " µg/m³",
        );
        if (Number.isFinite(p.pooled))
          line("Pooled station forecast " + fmt(p.pooled) + " µg/m³");
        line("OpenAQ " + p.station + " · ground sensor");
      } else if (mode === "cams") {
        line("CAMS Global · regional forecast", true);
        line(fmt(p.pm25) + " µg/m³ · 24 h");
        line("Native grid 0.4° · " + p.lat + "°N " + p.lon + "°E");
        line("Retrieved " + p.received.slice(0, 16).replace("T", " ") + " UTC");
      } else if (mode === "coverage") {
        line(
          p.kind === "gap"
            ? "Monitoring gap"
            : "Within 3 km of a reporting monitor",
          true,
        );
        line("Based on available D−5 means at issue");
      } else {
        line(p.cell + " · Experimental estimate", true);
        const key = ["E1", "E2", "E3"].includes(mode) ? mode : "pred";
        line(
          p[key] == null
            ? "No nearby station forecast"
            : fmt(p[key]) + " µg/m³ · 24 h",
        );
        line("E3 anchors within 25 km · " + p.anchors);
        if (!p.anchors) line("E1 fallback · increased uncertainty");
        line(
          "Selected E3 90% range " +
            fmt(p.lower) +
            " – " +
            fmt(p.upper) +
            " µg/m³",
        );
        line("Selected priority " + fmt(p.priority) + " / 100");
        line("Nearest reporting monitor " + fmt(p.distance_km) + " km");
        line(
          p.status === 1
            ? "Extrapolation · verify locally"
            : p.status === 2
              ? "Within 10 km of training site"
              : "Insufficient inputs",
        );
        line(
          "Built-up " +
            fmt(p.built * 100) +
            "% · Cropland " +
            fmt(p.crop * 100) +
            "%",
        );
        if (Number.isFinite(p.upwind_frp))
          line("Weighted upwind FRP " + fmt(p.upwind_frp) + " MW · context");
      }
      if (popup) popup.remove();
      popup = new maplibregl.Popup({ maxWidth: "300px" })
        .setLngLat(e.lngLat)
        .setDOMContent(box)
        .addTo(m);
    };
    m.on("click", click);
    return () => {
      m.off("click", click);
      popup?.remove();
    };
  }, [district, ready, mode, opacity, actual, pooled]);
  return (
    <section className="panel map">
      <div className="row">
        <h2>District forecast</h2>
        <button
          aria-pressed={actual}
          onClick={() => {
            showPooled(false);
            toggleActual(!actual);
          }}
        >
          {actual ? "Observed · show forecast" : "Forecast · show observed"}
        </button>
        <button onClick={() => map.current?.fitBounds(bounds, { padding: 25 })}>
          <LocateFixed size={16} />
          District
        </button>
      </div>
      {district?.grid && (
        <button
          aria-pressed={pooled}
          onClick={() => {
            showPooled(!pooled);
            toggleActual(false);
          }}
        >
          {pooled ? "Show measurements" : "Show pooled station forecasts"}
        </button>
      )}
      <Panel
        district={district}
        mode={mode}
        change={change}
        opacity={opacity}
        alpha={alpha}
      />
      {mode === "E2" && (
        <small>Gray cells lack a forecast station within 25 km.</small>
      )}
      {district?.grid && (
        <small>
          {district.sites.filter((x: D) => x.pooled != null).length} pooled
          forecasts · select a sensor to inspect its value. Outside 25 km the
          hybrid uses E1 alone with greater uncertainty.
        </small>
      )}
      <div className="canvas">
        <div ref={el} style={{ height: "100%" }} />
        {error && (
          <p className="overlay">
            WebGL unavailable. Use the station list below.
          </p>
        )}
        <div className="overlay">
          <Layers size={15} />{" "}
          {Object.keys(layers).map((k) => (
            <label key={k}>
              <input
                type="checkbox"
                checked={layers[k]}
                onChange={() => {
                  show({ ...layers, [k]: !layers[k] });
                  if (k === "Fires" && !layers.Fires && day.fires.length)
                    map.current?.fitBounds(
                      [
                        [72.15, 29.65],
                        [76.55, 33.45],
                      ],
                      { padding: 20 },
                    );
                }}
              />
              {k === "Gaps" ? "Base" : k}
            </label>
          ))}
        </div>
        <small className="credit">
          © OpenStreetMap contributors · geoBoundaries
        </small>
      </div>
      <div className="legend">
        <span>● Original station ML</span>
        {district?.grid && (
          <a href={"/hybrid/" + day.day + ".geojson"} download>
            Hybrid GeoJSON ↓
          </a>
        )}
        {district?.grid && (
          <span style={{ color: pooled ? "#008670" : "#193967" }}>
            ●{" "}
            {pooled
              ? "Pooled forecasts"
              : actual
                ? "Observed on issue day"
                : "Measured D−5"}
          </span>
        )}
        <span className="orange">● Event warning</span>
        <span>○ No forecast</span>
        {district?.grid && (
          <a href={"/api/district/" + day.day + "/tif"}>E1 TIFF ↓</a>
        )}
      </div>
      {actual && (
        <p>
          Numbers show observed means where available. A dash marks missing
          observations. Colors retain the forecast warning.
        </p>
      )}
      {layers.Fires && (
        <p>
          <Flame size={14} />{" "}
          {day.fires.length
            ? day.fires.length +
              " regional VIIRS detections in 24 h ending 6 h before issue."
            : "No confirmed fire coverage for this window."}
        </p>
      )}
      {layers.Facilities && (
        <p>
          Purple marks hospitals and blue marks schools. Select a point for its
          name.
        </p>
      )}
    </section>
  );
}
