# Dehumidifier Card

The humidifier card of Home Assistant has no fan speed, because a humidifier entity has none. A Gree dehumidifier has its fan speed in a separate select entity, see [entities.md](entities.md#dehumidifier).

`frontend/gree-dehumidifier.js` adds a card that works like the climate card for a dehumidifier. It is the humidifier card of Home Assistant, with the dial for the target humidity, and below it:

- the modes as a row of icons
- the fan speeds as a row of icons, with the same icons as the climate fan modes
- the on and off toggle

The active mode and fan speed have a grey background. The fan speed row uses no color.

The file also has the fan speed row on its own, as a card feature and as a card.

| Type | What it is |
|---|---|
| `custom:gree-dehumidifier-card` | The full card. |
| `custom:gree-fan-speed` | The fan speed row as a card feature, to put inside another card. |
| `custom:gree-fan-speed-card` | The fan speed row as a card on its own. |

## Install

The integration does not install the file. Do it once by hand:

1. Copy `frontend/gree-dehumidifier.js` to `/config/www/gree-dehumidifier.js` on your Home Assistant.
2. Go to **Settings → Dashboards**, open the menu at the top right and pick **Resources**. If you do not see it, turn on **Advanced mode** in your user profile.
3. Add a resource with the URL `/local/gree-dehumidifier.js?v=1` and the type **JavaScript module**.
4. Reload the browser.

After you copy a new version of the file, raise the number in `?v=1`, so the browser does not use the old one.

The fan speed row needs the Fan Speed select. On a dehumidifier set up before 5.1.1, tick the feature **Fan Speed** in Reconfigure first. Without the select, the row is not shown.

## Dehumidifier card

```yaml
type: custom:gree-dehumidifier-card
entity: humidifier.corridor_dehumidifier
```

The card finds the fan speed select by its name: the humidifier name plus `_fan_speed`. For `humidifier.corridor_dehumidifier` that is `select.corridor_dehumidifier_fan_speed`.

| Option | Default | What it does |
|---|---|---|
| `entity` | required | The humidifier entity. |
| `name` | the entity name | The name on the card. |
| `show_current_as_primary` | `false` | Show the current humidity large, instead of the target. |
| `show_modes` | `true` | Show the modes. |
| `mode_style` | `icons` | `icons` or `dropdown`. |
| `modes` | all modes | Which modes to show, such as `[dehumidify, dry]`. |
| `show_fan_speed` | `true` | Show the fan speeds. |
| `fan_speed_entity` | see above | The fan speed select, when it has another name. |
| `fan_speeds` | Low, Medium, High, Auto | Which fan speeds to show, in this order. |
| `fan_speed_icons` | see below | An icon per fan speed, such as `{low: mdi:fan-speed-1}`. |
| `show_toggle` | `true` | Show the on and off toggle. |
| `features` | none | More card features, added at the end. |

The mode icons come from the integration: `mdi:water-percent` for Dehumidify, `mdi:hanger` for Dry and `mdi:air-purifier` for Purify.

## Fan speed row on its own

As a feature of another card, such as the humidifier card:

```yaml
type: humidifier
entity: humidifier.corridor_dehumidifier
features:
  - type: custom:gree-fan-speed
```

As a card:

```yaml
type: custom:gree-fan-speed-card
entity: select.corridor_dehumidifier_fan_speed
```

| Option | Default | What it does |
|---|---|---|
| `entity` | the feature finds it as above, required for the card | The select entity to control. |
| `options` | Low, Medium, High, Auto, as far as the select has them | Which buttons to show, in this order. |
| `icons` | `low` `mdi:fan-chevron-down`, `medium` `mdi:fan`, `high` `mdi:fan-chevron-up`, `auto` `mdi:fan-auto` | An icon per option. An option without one gets `mdi:fan`. |

The row works for any select entity, not only a Gree one.

To change the colors of the row, set `--gree-fan-speed-active` (the active button) and `--gree-fan-speed-background` (the row) in your theme.

When the select is unavailable, the buttons are greyed out and do nothing.
