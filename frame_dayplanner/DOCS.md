# Frame Dayplanner

Shows a kid-friendly day planner on a Samsung **The Frame** in art mode:
day, date, a big analog clock, weather for morning/afternoon/evening,
events (weekly, custom, holidays, calendars), a sum and a *klankzuiver* word.

Every minute a fresh image is rendered on your Home Assistant server and
uploaded to the TV. When the schedule (or a test run) ends, the art that was
showing before is restored and the uploaded planner images are deleted.

## Settings

The easiest way to configure everything is the **Settings** tab on the
Dayplanner page (sidebar). It has an icon search with previews (Dutch words such
as *fiets* or *zwemmen* work too), day buttons, time and date pickers, dropdowns
with your weather and calendar entities, and colour pickers. The preview updates
while you edit; **Save** stores the settings in the add-on configuration and
applies them right away. The *Configuration* tab and *Edit in YAML* keep working.

## First start

1. Give the TV a fixed IP address in your router.
2. Fill in **TV IP address** on the *Configuration* tab and save.
3. Open **Dayplanner** in the sidebar and click **Connect to TV**. The TV
   shows a prompt to allow *FrameDayplanner*. Accept it with the remote.
   The token is saved, so this happens only once.
4. Click **Start now** to test it for a few minutes. Fill in **As if it is**
   (or click *tomorrow 07:00*) to see how the planner will look at another
   time: the TV shows that day and time and the clock runs on from there. The
   preview follows the chosen time too, without starting a test.

## Schedule

```yaml
schedule:
  - days: mon-fri       # mon-fri, sat,sun, daily, weekdays, weekend, ma,wo,vr
    start: "07:00"
    end: "08:30"
```

**Also show around events** (`schedule_events`, on by default): every event
with a start time switches the planner on outside the schedule too, from
`schedule_event_minutes` (default 30) before until the event ends. With
`leave_before` the prep time counts from the time to leave: Zwemles 14:00,
leave 45 min before, prep 30 min → shown 12:45–15:00. Timed events from your
HA calendars count too (after the word filters); all-day events don't. A
countdown ring that starts earlier switches the planner on at the start of the ring.

Outside these windows nothing happens. *Stop & restore* during a window ends
it until the next window.

## Waking the TV

With **Wake the TV** (`wake_tv`, on by default) the planner switches the TV on
when it should be shown (a schedule window, an event or a test run) and the TV
is off or in standby, for example in the morning:

1. Wake-on-LAN to the TV's MAC address. The MAC is learned automatically while
   the TV is on (see the Status tab), or fill in `tv_mac` yourself.
2. Still in standby: a press on the power button.
3. It came up with the normal TV picture: switch to art mode.

It tries at most 3 times per window, so a TV that someone switches off on
purpose stays off. A TV that is on and showing TV is never interrupted
(`only_in_art_mode`).

On the TV, enable **Settings > General > Network > Expert settings > Power on
with mobile** (called *Wake on LAN* on some models), otherwise a TV that is fully
off cannot be woken over the network. The app uses the host network for this
(Wake-on-LAN packets are broadcasts).

## Rotating the TV (Auto Rotating Accessory)

A small extra, separate from the planner: rotate a Frame on Samsung's
motorised mount from Home Assistant. Samsung rotates it when you **hold Multi View
on the remote for 3 seconds**; the app sends exactly that (`rotate_key`
`KEY_MULTI_VIEW`, `rotate_hold_seconds` 3; change them if your model uses another key).

* **Status tab:** button *Rotate TV ⟳*.
* **Sensor:** `sensor.frame_tv_orientation` = `portrait` / `landscape` (read from the
  TV when it is on, otherwise the last known one).
* **Action** for automations (rotates only when needed with `to`; without `to` it toggles):

In the automation editor: *Add action → Other actions → Fire event*, event type
`frame_dayplanner`, event data `{action: rotate, to: landscape}`. In YAML:

```yaml
- event: frame_dayplanner
  event_data:
    action: rotate
    to: landscape            # portrait | landscape | (empty = toggle)
```

### Automatically

Turn on **Rotate automatically** (`rotate_auto`): the app checks every 10 seconds
whether the TV is in art mode or showing TV, and on a change rotates to
`rotate_art` (default portrait) or `rotate_tv` (default landscape). Only on a
change, so if you rotate by hand it stays that way until the next switch.

### With a power plug

The art mode check needs the TV's network connection. If you prefer a smart plug
with power readings (art mode uses far less power than watching TV):

```yaml
automation:
  - alias: Frame landscape when watching
    triggers:
      - trigger: numeric_state
        entity_id: sensor.frame_plug_power
        above: 60
        for: "00:00:10"
    actions:
      - event: frame_dayplanner
        event_data: {action: rotate, to: landscape}
  - alias: Frame portrait in art mode
    triggers:
      - trigger: numeric_state
        entity_id: sensor.frame_plug_power
        below: 40
        for: "00:00:30"
    actions:
      - event: frame_dayplanner
        event_data: {action: rotate, to: portrait}
```

Check the power of your TV in both modes first and pick thresholds in between.

## Layout

Each orientation has its own list of columns. `width` is relative.
In `modules`:

* `,` starts a new row
* `|` puts modules side by side in one row
* `name:2.5` overrides the height weight of a module

| Module    | What it shows |
|-----------|---------------|
| `day`     | MAANDAG, on the colour of the day (`day_background`) |
| `date`    | 20 november |
| `clock`   | Analog (or digital) clock, with arcs for today's timed events |
| `time`    | Digital time only |
| `weather` | Morning / afternoon / evening icon and temperature |
| `events`  | Today's events, highlighted ones big and in capitals |
| `sum`     | A sum, e.g. `3 + 4 = ?` |
| `word`    | A klankzuiver word, e.g. `vis` |
| `week`    | The coming 7 days, one colour per day, with event icons. `week_start`: `monday` (default) or `sunday` first, every tile showing the next occurrence of that day; or `today` on top |
| `spacer`, `line` | Empty space or a thin line |

Portrait default:

```yaml
layout_portrait:
  - width: 80
    modules: "day, date, clock, weather, events, sum | word"
  - width: 20
    modules: "week"
```

## Countdown ring on the clock

Every event has three times and one ring:

| Setting | Meaning | School example |
|---|---|---|
| `start` / `end` | the event itself | 08:30 – 14:00 |
| `leave_before` | minutes before the start the child has to leave (optional) | 10 → leave at 08:20 |
| `countdown` | a countdown ring on the clock: on/off | on |
| `countdown_minutes` | how long the ring is (1–60, default 30) | 20 |

The ring **ends at the time to leave**, or at the start when there is no
`leave_before`. School above: ring 08:00 – 08:20, ending at 08:20 with the
school icon. When the minute hand reaches the icon, it's time to go.

```yaml
events:
  - title: School
    when: mon-fri
    icon: mdi:school
    start: "08:30"
    end: "14:00"
    leave_before: 10
    countdown: true
    countdown_minutes: 20
    show: none          # only on the clock; list, week = also in the list / week strip
```

* The ring is drawn on the **minute scale** (a band just inside the rim) and shows
  up 60 minutes before it ends. The part that has passed fades out.
* Below the clock a label shows the deadline: *08:20 School: vertrekken*, with
  *(nog 12 min)* in the last `clock_slot_countdown_minutes` (default 60). While
  the ring runs the label is filled with the colour of the current minute.
* The colour shows the **minutes left** until the end of the ring:

  | Minutes left | Colour | Leave at 8:20 |
  |---|---|---|
  | more than 15 | green | until 8:05 |
  | 15 – 10 | orange | 8:05 – 8:10 |
  | 10 – 5 | red | 8:10 – 8:15 |
  | last 5 | purple | 8:15 – 8:20 |

  The colours blend smoothly. A ring shorter than 20 minutes stretches the whole
  scale over its length, so every ring starts green (a 10 minute ring: green,
  yellow, orange, red, purple in 10 minutes). `clock_slot_gradient: false` uses the
  event's own colour.
* Timed events are also arcs on the **outer ring** (hour scale, `clock_event_arcs`)
  from 60 minutes before they start until they end; not while their countdown ring
  is on the clock, so nothing is drawn twice.
* The clock dial shows the current half of the day (24-hour time): before 12:00
  only morning items, after 12:00 only afternoon/evening ones.

`show` decides where else an event appears: `list` (the events module) and/or
`week` (an icon on the week strip). Default both; `show: none` = only on the clock.

Older settings are converted automatically (and saved that way the next time you
save the settings): old clock time slots and `show: countdown` events become an
event starting at their end time with a ring as long as the old range (Naar school
08:00–08:30 → start 08:30, 30 minute ring), and events with `leave_before` get a
countdown ring as long as the old lead-in.

## Hidden figure

Every day a small figure is hidden in an empty spot on the planner (never on text, tiles or the clock) (a new spot each
day, or each hour/session with `puzzle_refresh`). By default it is one of the
`hidden_icons` (icons or emoji, e.g. `🐒`). To use your own picture, for example a drawing by your child, put a
PNG with a transparent background in `/share/dayplanner/` (via the Samba or
File editor add-on) and set `hidden_image: /share/dayplanner/figure.png`.
A folder works too; a different picture is picked every day.
Make it harder with a smaller `hidden_size`, or hide several with `hidden_count`.

## Events

```yaml
events:
  - title: Zwemdag
    when: mon                # weekly
    icon: mdi:swim           # any Material Design Icon
    start: "14:00"           # optional: shows an arc on the clock
    end: "17:00"
    leave_before: 15         # optional: time to leave
    countdown: true          # optional: countdown ring ending at the time to leave
    countdown_minutes: 30
    highlight: true          # big, in capitals
  - title: Spelen met Fedde
    when: 2026-11-20         # once
  - title: Bibliotheek
    when: monthly 1st wed    # every month: 'monthly 15', 'monthly 2nd tue', 'monthly last fri'
    icon: mdi:book-open-variant
  - title: Verjaardag oma
    when: 03-14              # every year (MM-DD)
    icon: mdi:cake-variant
  - title: Kerstvakantie
    when: 2026-12-19..2027-01-03
```

**Icons:** `icon` is a Material Design Icon (`mdi:swim`), a colour emoji
(`🐒`, `⚽`, `🎂`; about 1900 available) or a letter, number or short word that
is shown in the bubble instead (`A`, `3`, `GYM`). The icon search on the
Settings tab finds both icons and emoji, in English and Dutch (*aap*, *fiets*). A lower-case word
that is also an icon name is an icon; write `text:swim` to show the word.
This works for events and icon rules.

**Time to leave and countdown ring:** `leave_before`, `countdown` and
`countdown_minutes`, see *Countdown ring on the clock*.

Multiple rules in one `when` can be separated with `;`. `monthly 31` means the
last day of every month. The **Settings** tab on the Dayplanner page has a picker
for all of these.

**Calendars:** add calendar entities (e.g. a Google or CalDAV calendar).
Use include / exclude words to filter, and icon rules (`zwem=mdi:swim`)
to pick icons.

**Holidays:** public holidays from the `holidays` library for the chosen
country, plus (for NL/BE) Sinterklaas, Sint-Maarten, Moederdag, Vaderdag,
Dierendag and Valentijnsdag.

## Sums and words

* `sum_operations`: `+`, `+,-`, `x`, `x,:` …
* `sum_max`: the highest number (for `+`/`-`) or the highest table (for `x`/`:`)
* `sum_terms`: 2 to 4 numbers
* `sum_missing`: `random` sometimes asks `3 + ? = 7`
* `word_patterns`: `mkm` (vis), `mk,km` (zee, ik), `mmkm` (slak), `mkmm` (kast), `mmkmm` (plant)
* `word_max_letters` and `word_digraphs` (aa, oo, oe, ui, ij …) control the difficulty
* `word_custom_list` replaces the built-in list with your own words

The sum and word stay the same all day (or hour / session, see `puzzle_refresh`).

## Automations

The add-on listens to the event `frame_dayplanner` with data
`action: test | stop | push | rotate`, `minutes` (for `test`), `to` (for `rotate`, see Rotating the TV) and optionally `at`
(`"07:00"` = the next 07:00, or `"2026-11-16T07:00"`) to pretend another time. In a script or
automation:

```yaml
- event: frame_dayplanner
  event_data:
    action: test
    minutes: 15
```

A dashboard button example:

```yaml
type: button
name: Dagplanner 15 min
icon: mdi:calendar-clock
tap_action:
  action: call-service
  service: script.dagplanner_test
```

with script:

```yaml
dagplanner_test:
  sequence:
    - event: frame_dayplanner
      event_data:
        action: test
        minutes: 15
```

Status is published as `sensor.frame_dayplanner` (`idle`, `schedule`, `test`).

## Themes

| Theme | Look |
|-------|------|
| `paper` | Warm, flat paper colour |
| `paper-texture` | The same colours with a real paper look: grain, fibres, soft clouds, darker edges |
| `kraft` | Brown kraft paper, coarser fibres |
| `chalkboard` | Dark green board with chalk-white writing and wipe smudges |
| `white` | Clean white |
| `dark` | Dark grey |

The textures are generated by the add-on (no image files). Textured frames are
about 1 MB instead of ~400 kB, so uploading takes a little longer; the upload
lead time adapts automatically. Day colours that would almost disappear into
the background are lightened automatically.

## Weather

Set `weather_entity` to a weather entity that exists in your Home Assistant.
The **Weather check** on the Dayplanner page lists all your weather entities
and which forecast each one supports.

Recommended: **Meteorologisk institutt (Met.no)**. It's free, needs no account,
is built into Home Assistant and gives an *hourly* forecast, so morning,
afternoon, evening and night each get their own weather. Add it via
*Settings → Devices & services → Add integration → Meteorologisk institutt*;
the entity is usually `weather.forecast_home`.

Alternatives: *OpenWeatherMap* (hourly, free API key) or *Buienradar*
(daily forecast only, so the periods of one day show the same day forecast;
the current period uses the actual conditions).

Periods that have already passed show the forecast that was shown earlier
that day; right after a restart they show *–*.

**Night** (`weather_night`, on by default): a fourth section *nacht* for the
coming night, 00:00–06:00 (the forecast for 02:00). Before 06:00 it is the night
you are in. It uses night icons: a moon instead of the sun when it is clear, a
moon behind a cloud when partly cloudy. Turn it off for three sections as before.

## Notes

* Uploading a 4K image takes a few seconds; `lead_seconds` starts early so
  the minute changes on time. Use `1080p` if your TV is slow.
* With **Only in art mode** on, nothing is pushed while someone is watching TV.
* Portrait: the TV must be physically in portrait (rotating mount); the image
  is rendered portrait (2160 × 3840).
