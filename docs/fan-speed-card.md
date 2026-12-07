# Fan Speed Buttons

The humidifier card has no fan speed, because a Home Assistant humidifier entity has none. A dehumidifier has its fan speed in a separate select entity, see [entities.md](entities.md#dehumidifier). The select-options card feature only shows a dropdown.

`frontend/gree-fan-speed.js` adds a row of fan speed buttons with the same icons as the climate fan modes. The active speed has a grey background. It uses no color.

It comes in two forms:

- `custom:gree-fan-speed`, a card feature. It goes inside another card, such as the humidifier card.
- `custom:gree-fan-speed-card`, a card on its own.

## Install

The integration does not install the file. Do it once by hand:

1. Copy `frontend/gree-fan-speed.js` to `/config/www/gree-fan-speed.js` on your Home Assistant.
2. Go to **Settings → Dashboards**, open the menu at the top right and pick **Resources**. If you do not see it, turn on **Advanced mode** in your user profile.
3. Add a resource with the URL `/local/gree-fan-speed.js?v=1` and the type **JavaScript module**.
4. Reload the browser.

After you copy a new version of the file, raise the number in `?v=1`, so the browser does not use the old one.

## Card feature

Add it to the features of the humidifier card:

```yaml
type: humidifier
entity: humidifier.corridor_dehumidifier
features:
  - type: humidifier-modes
    style: dropdown
  - type: humidifier-toggle
  - type: custom:gree-fan-speed
```

Without `entity`, the feature uses the select whose name is the humidifier name plus `_fan_speed`. For `humidifier.corridor_dehumidifier` that is `select.corridor_dehumidifier_fan_speed`. Set `entity` when your select has another name:

```yaml
  - type: custom:gree-fan-speed
    entity: select.my_fan_speed
```

## Card

```yaml
type: custom:gree-fan-speed-card
entity: select.corridor_dehumidifier_fan_speed
```

## Options

Both forms take the same options.

| Option | Default | What it does |
|---|---|---|
| `entity` | see above for the feature, required for the card | The select entity to control. |
| `options` | Low, Medium, High, Auto, as far as the select has them | Which buttons to show, in this order. Use the option names of the select, such as `low`. |
| `icons` | `low` `mdi:fan-chevron-down`, `medium` `mdi:fan`, `high` `mdi:fan-chevron-up`, `auto` `mdi:fan-auto` | An icon per option, such as `icons: {low: mdi:fan-speed-1}`. |

The buttons work for any select entity, not only a Gree one. An option without an icon in the list gets `mdi:fan`.

To change the colors, set `--gree-fan-speed-active` (the active button) and `--gree-fan-speed-background` (the row) in your theme.

When the select is unavailable, the buttons are greyed out and do nothing.
