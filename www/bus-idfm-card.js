/**
 * Bus IDFM Card — Lovelace custom card pour les horaires temps réel IDFM
 * Affiche les prochains passages de bus pour les lignes configurées.
 */

const CARD_VERSION = "1.0.0";

class BusIdfmCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._entities = [];
  }

  static getStubConfig() {
    return {
      title: "Prochains Bus",
      entities: [
        { entity: "sensor.bus_186_leclerc", line: "186", color: "#0057A8" },
        { entity: "sensor.bus_323_leclerc", line: "323", color: "#00796B" },
      ],
    };
  }

  setConfig(config) {
    if (!config.entities || !Array.isArray(config.entities) || config.entities.length === 0) {
      throw new Error("La configuration doit inclure au moins une entité dans `entities`.");
    }
    this._config = config;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  _getBusData() {
    return (this._config.entities || []).map((item) => {
      const entityId = typeof item === "string" ? item : item.entity;
      const stateObj = this._hass?.states[entityId];

      if (!stateObj) {
        return {
          entityId,
          line: item.line || entityId,
          color: item.color || "#0057A8",
          departures: [],
          available: false,
        };
      }

      return {
        entityId,
        line: item.line || stateObj.attributes.line || "?",
        color: item.color || "#0057A8",
        departures: stateObj.attributes.departures || [],
        available: stateObj.state !== "unavailable",
      };
    });
  }

  _formatMinutes(minutes) {
    if (minutes === 0) return "À l'arrêt";
    if (minutes === 1) return "1 min";
    return `${minutes} min`;
  }

  _renderDepartures(departures, lineColor) {
    if (!departures.length) {
      return `<div class="no-departures">Aucun passage prévu</div>`;
    }

    return departures
      .map((dep) => {
        const urgency =
          dep.minutes === 0 ? "urgent" : dep.minutes <= 3 ? "soon" : "";
        const realtimeDot = dep.realtime
          ? `<span class="rt-dot" title="Temps réel">●</span>`
          : `<span class="rt-dot scheduled" title="Horaire théorique">○</span>`;

        return `
          <div class="departure ${urgency}">
            <span class="dep-min">${this._formatMinutes(dep.minutes)}</span>
            <span class="dep-dest">${dep.destination || "—"}</span>
            <span class="dep-time">${dep.time}</span>
            ${realtimeDot}
          </div>`;
      })
      .join("");
  }

  _renderLine(bus) {
    const badge = `
      <div class="line-badge" style="background:${bus.color}">
        <span class="line-num">${bus.line}</span>
      </div>`;

    const content = bus.available
      ? this._renderDepartures(bus.departures, bus.color)
      : `<div class="no-departures error">Entité indisponible : ${bus.entityId}</div>`;

    return `
      <div class="bus-block">
        <div class="bus-row">
          ${badge}
          <div class="departures-list">${content}</div>
        </div>
      </div>`;
  }

  _render() {
    if (!this._config) return;

    const title = this._config.title || "Prochains Bus";
    const now = new Date().toLocaleTimeString("fr-FR", {
      hour: "2-digit",
      minute: "2-digit",
    });

    const busData = this._hass ? this._getBusData() : [];

    const lines = busData
      .map((bus, i) => {
        const divider = i < busData.length - 1 ? `<div class="divider"></div>` : "";
        return this._renderLine(bus) + divider;
      })
      .join("");

    this.shadowRoot.innerHTML = `
      <style>${this._styles()}</style>
      <ha-card>
        <div class="card-header">
          <span class="card-title">🚌 ${title}</span>
          <span class="card-updated">Màj ${now}</span>
        </div>
        <div class="card-body">
          ${lines || '<div class="no-departures">Chargement…</div>'}
        </div>
      </ha-card>`;
  }

  _styles() {
    return `
      :host { display: block; }

      ha-card {
        overflow: hidden;
        border-radius: var(--ha-card-border-radius, 12px);
      }

      /* ─── Header ─────────────────────────────── */
      .card-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 10px 16px;
        background: linear-gradient(135deg, #1565C0 0%, #0D47A1 100%);
        color: #fff;
      }
      .card-title {
        font-size: 0.95rem;
        font-weight: 700;
        letter-spacing: 0.4px;
      }
      .card-updated {
        font-size: 0.7rem;
        opacity: 0.75;
      }

      /* ─── Body ───────────────────────────────── */
      .card-body {
        padding: 8px 0 4px;
      }

      .bus-block {
        padding: 8px 14px;
      }
      .bus-row {
        display: flex;
        gap: 12px;
        align-items: flex-start;
      }

      /* ─── Line badge ──────────────────────────── */
      .line-badge {
        flex-shrink: 0;
        width: 48px;
        height: 48px;
        border-radius: 10px;
        display: flex;
        align-items: center;
        justify-content: center;
        box-shadow: 0 2px 6px rgba(0,0,0,0.25);
      }
      .line-num {
        color: #fff;
        font-size: 1rem;
        font-weight: 900;
        letter-spacing: -0.5px;
      }

      /* ─── Departures ──────────────────────────── */
      .departures-list {
        flex: 1;
        display: flex;
        flex-direction: column;
        gap: 4px;
        min-width: 0;
      }

      .departure {
        display: grid;
        grid-template-columns: 72px 1fr auto 14px;
        gap: 6px;
        align-items: center;
        padding: 5px 8px;
        border-radius: 7px;
        background: var(--secondary-background-color, #f0f0f0);
        font-size: 0.82rem;
        transition: background 0.15s;
      }
      .departure.soon   { background: #fff8e1; }
      .departure.urgent { background: #ffebee; }

      .dep-min {
        font-weight: 700;
        color: var(--primary-text-color, #212121);
        white-space: nowrap;
      }
      .departure.soon   .dep-min { color: #e65100; }
      .departure.urgent .dep-min { color: #b71c1c; }

      .dep-dest {
        color: var(--secondary-text-color, #555);
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
        font-size: 0.78rem;
      }

      .dep-time {
        color: var(--secondary-text-color, #777);
        font-size: 0.75rem;
        white-space: nowrap;
      }

      .rt-dot {
        font-size: 0.55rem;
        color: #43a047;
        text-align: center;
      }
      .rt-dot.scheduled {
        color: var(--disabled-text-color, #aaa);
      }

      .no-departures {
        font-size: 0.8rem;
        color: var(--secondary-text-color, #888);
        font-style: italic;
        padding: 4px 8px;
      }
      .no-departures.error { color: #c62828; }

      /* ─── Divider ─────────────────────────────── */
      .divider {
        height: 1px;
        background: var(--divider-color, #e0e0e0);
        margin: 4px 14px;
      }
    `;
  }

  getCardSize() {
    const lineCount = this._config?.entities?.length ?? 1;
    const depsPerLine = 3;
    return 1 + lineCount * depsPerLine;
  }
}

customElements.define("bus-idfm-card", BusIdfmCard);

window.customCards = window.customCards || [];
window.customCards.push({
  type: "bus-idfm-card",
  name: "Bus IDFM",
  description: `Affiche les prochains passages de bus IDFM en temps réel (v${CARD_VERSION})`,
  preview: true,
});

console.info(
  `%c BUS-IDFM-CARD %c v${CARD_VERSION} `,
  "background:#0057A8;color:#fff;font-weight:700;padding:2px 4px;border-radius:3px 0 0 3px",
  "background:#e0e0e0;color:#333;padding:2px 4px;border-radius:0 3px 3px 0"
);
