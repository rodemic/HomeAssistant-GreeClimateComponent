/*
 * Gree fan speed: a row of fan speed buttons for a select entity, such as
 * the Fan Speed select of a Gree dehumidifier. The active speed is
 * highlighted.
 *
 * It comes in two forms:
 * - a card feature, "custom:gree-fan-speed", to put inside another card,
 *   such as the humidifier card
 * - a card, "custom:gree-fan-speed-card", to use on its own
 *
 * See docs/fan-speed-card.md.
 */

const VERSION = "1.0.0";

const DEFAULT_ICONS = {
  auto: "mdi:fan-auto",
  low: "mdi:fan-chevron-down",
  medium: "mdi:fan",
  high: "mdi:fan-chevron-up",
};

const DEFAULT_ORDER = ["low", "medium", "high", "auto"];

const STYLE = `
  :host {
    display: block;
  }
  .row {
    position: relative;
    display: flex;
    gap: var(--feature-button-spacing, 12px);
    height: var(--feature-height, 42px);
    padding: 0;
    box-sizing: border-box;
    border-radius: var(--feature-border-radius, 12px);
    overflow: hidden;
  }
  .row::before {
    content: "";
    position: absolute;
    inset: 0;
    background: var(--gree-fan-speed-background, var(--disabled-color));
    opacity: 0.2;
    pointer-events: none;
  }
  button {
    position: relative;
    flex: 1;
    display: flex;
    align-items: center;
    justify-content: center;
    min-width: 0;
    margin: 0;
    padding: 0;
    border: none;
    border-radius: var(--feature-border-radius, 12px);
    background: none;
    color: var(--primary-text-color);
    cursor: pointer;
    transition: background-color 180ms ease-in-out;
    --mdc-icon-size: 20px;
  }
  button:focus-visible {
    outline: 2px solid var(--primary-text-color);
    outline-offset: -2px;
  }
  button.active {
    background: var(--gree-fan-speed-active, var(--disabled-color));
  }
  .row.disabled button {
    cursor: not-allowed;
    opacity: 0.5;
  }
  .card {
    padding: 12px;
  }
`;

function optionsOf(stateObj, config) {
  if (Array.isArray(config.options) && config.options.length) {
    return config.options;
  }
  const options = (stateObj && stateObj.attributes.options) || [];
  const known = DEFAULT_ORDER.filter((option) => options.includes(option));
  const rest = options.filter((option) => !DEFAULT_ORDER.includes(option));
  return [...known, ...rest];
}

function iconOf(option, config) {
  return (config.icons && config.icons[option]) || DEFAULT_ICONS[option] || "mdi:fan";
}

function labelOf(hass, stateObj, option) {
  if (hass && stateObj && typeof hass.formatEntityState === "function") {
    return hass.formatEntityState(stateObj, option);
  }
  return option;
}

class GreeFanSpeed extends HTMLElement {
  constructor() {
    super();
    this._config = {};
    this._hass = undefined;
    this._rendered = "";
    this.attachShadow({ mode: "open" });
  }

  static getStubConfig() {
    return { type: "custom:gree-fan-speed" };
  }

  setConfig(config) {
    if (!config) {
      throw new Error("Invalid configuration");
    }
    this._config = config;
    this._rendered = "";
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  // The card gives a feature the entity of the card. This feature controls
  // its own select entity, so it only needs them to find a default.
  set context(context) {
    this._context = context;
  }

  set stateObj(stateObj) {
    this._cardStateObj = stateObj;
  }

  _entityId() {
    if (this._config.entity) {
      return this._config.entity;
    }
    const cardEntity =
      (this._context && this._context.entity_id) ||
      (this._cardStateObj && this._cardStateObj.entity_id);
    if (!cardEntity || !this._hass) {
      return undefined;
    }
    // humidifier.living_room -> select.living_room_fan_speed
    const objectId = cardEntity.split(".")[1];
    const guess = `select.${objectId}_fan_speed`;
    return this._hass.states[guess] ? guess : undefined;
  }

  _render() {
    if (!this._hass) {
      return;
    }
    const entityId = this._entityId();
    const stateObj = entityId ? this._hass.states[entityId] : undefined;
    const options = optionsOf(stateObj, this._config);
    const current = stateObj ? stateObj.state : undefined;
    const disabled = !stateObj || current === "unavailable";

    const key = JSON.stringify([entityId, current, options, disabled]);
    if (key === this._rendered) {
      return;
    }
    this._rendered = key;

    const row = document.createElement("div");
    row.className = disabled ? "row disabled" : "row";
    row.setAttribute("role", "radiogroup");

    for (const option of options) {
      const button = document.createElement("button");
      const active = option === current;
      button.className = active ? "active" : "";
      button.setAttribute("role", "radio");
      button.setAttribute("aria-checked", active ? "true" : "false");
      const label = labelOf(this._hass, stateObj, option);
      button.setAttribute("aria-label", label);
      button.title = label;
      button.disabled = disabled;
      const icon = document.createElement("ha-icon");
      icon.setAttribute("icon", iconOf(option, this._config));
      button.appendChild(icon);
      button.addEventListener("click", (event) => {
        event.stopPropagation();
        this._select(entityId, option);
      });
      row.appendChild(button);
    }

    const style = document.createElement("style");
    style.textContent = STYLE;
    this.shadowRoot.replaceChildren(style, this._wrap(row));
  }

  _wrap(row) {
    return row;
  }

  _select(entityId, option) {
    if (!entityId || !this._hass) {
      return;
    }
    const stateObj = this._hass.states[entityId];
    if (!stateObj || stateObj.state === option) {
      return;
    }
    this._hass.callService("select", "select_option", {
      entity_id: entityId,
      option,
    });
  }
}

class GreeFanSpeedCard extends GreeFanSpeed {
  static getStubConfig(hass) {
    const entity = Object.keys((hass && hass.states) || {}).find((id) =>
      id.startsWith("select.") && id.endsWith("_fan_speed")
    );
    return { type: "custom:gree-fan-speed-card", entity: entity || "" };
  }

  setConfig(config) {
    if (!config || !config.entity) {
      throw new Error("Set entity to a select entity, such as the Fan Speed select");
    }
    super.setConfig(config);
  }

  getCardSize() {
    return 1;
  }

  _wrap(row) {
    const card = document.createElement("ha-card");
    const inner = document.createElement("div");
    inner.className = "card";
    inner.appendChild(row);
    card.appendChild(inner);
    return card;
  }
}

if (!customElements.get("gree-fan-speed")) {
  customElements.define("gree-fan-speed", GreeFanSpeed);
}
if (!customElements.get("gree-fan-speed-card")) {
  customElements.define("gree-fan-speed-card", GreeFanSpeedCard);
}

window.customCardFeatures = window.customCardFeatures || [];
if (!window.customCardFeatures.some((feature) => feature.type === "gree-fan-speed")) {
  window.customCardFeatures.push({
    type: "gree-fan-speed",
    name: "Gree fan speed",
    supported: () => true,
    configurable: true,
  });
}

window.customCards = window.customCards || [];
if (!window.customCards.some((card) => card.type === "gree-fan-speed-card")) {
  window.customCards.push({
    type: "gree-fan-speed-card",
    name: "Gree fan speed",
    description: "Fan speed buttons for a select entity, with the active speed highlighted.",
  });
}

console.info(`gree-fan-speed ${VERSION}`);
