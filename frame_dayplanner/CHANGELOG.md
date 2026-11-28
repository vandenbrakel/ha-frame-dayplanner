# Changelog

## 0.16.0

- Night weather: a fourth weather section *nacht* for the coming night (00:00-06:00), with night
  icons (moon instead of sun when clear, moon behind a cloud when partly cloudy). Setting
  *Night weather* (on by default) to go back to three sections

## 0.15.2

- Short countdown rings (under 20 minutes) always start green: the whole green, yellow, orange,
  red, purple scale is stretched over the ring instead of starting at orange

## 0.15.1

- Fix: unticking everything under Show (only on the clock) was stored as an empty value, which the
  settings form dropped, so the event fell back to list + week strip. It is now stored as
  `show: none`; existing empty values are converted

## 0.15.0

- Events redesigned around clear times: **start**, **end**, **leave before** (minutes), and a
  separate **countdown ring** (on/off + length, default 30 minutes). The ring ends at the time to
  leave, or at the start without leave before. School 08:30, leave 10, ring 20 = ring 08:00-08:20
- The label below the clock shows the deadline (*08:20 School: vertrekken*) and counts down to it
- The outer ring shows the event itself (start-end) only; no more lead-ins there, and nothing is
  drawn twice while the countdown ring is on the clock
- "Show" is now only list / week strip; the countdown is its own setting
- Old settings are converted automatically: time slots and `show: countdown` events (start = old
  end, ring = old range), events with `leave before` (ring as long as the old lead-in)

## 0.14.1

- The TV's MAC address (for waking it) is learned right after start and every minute until known,
  instead of only when a planner session starts. Changing the TV IP forgets it

## 0.14.0

- Rotate the TV on the Auto Rotating Accessory: holds Multi View for 3 seconds (key and time
  configurable). Button on the Status tab, `sensor.frame_tv_orientation`, and an action for
  automations: event `frame_dayplanner` with `action: rotate` (optionally `to: portrait|landscape`,
  only rotates when needed)
- Rotate automatically (option): portrait in art mode, landscape when watching TV
- Docs: example automations with a power plug

## 0.13.0

- Wake the TV: when the planner should show (morning schedule, event, test) and the TV is off or in
  standby, it is switched on in art mode (Wake-on-LAN, power key, art mode). At most 3 tries per
  window; never interrupts someone watching TV. The MAC address is learned automatically
- The app now uses the host network (needed for Wake-on-LAN broadcasts)

## 0.12.0

- Clock time slots are merged into Events. Every event has a new **Show** setting: in the list,
  in the week strip and/or as a **countdown on the clock** (the old time slot: label below the clock
  and a band on the minute scale). Existing time slots are moved into Events automatically
  (show: countdown) and saved that way the next time you save the settings
- A countdown without an end time counts down to its start
- The countdown band only paints the real range (school 08:00-08:30 = minute 0 to 30), while it
  already shows up 60 minutes before the end (07:30)
- Countdown events now also switch the planner on around them (Schedule -> Also show around events)

## 0.11.1

- The time slot countdown (from 60 minutes before the end) is drawn on the minute band instead of
  as a short stub on the hour ring, with the slot icon at the end time

## 0.11.0

- Time slots count down on the outer ring like events: from 60 minutes before the end of the slot
  (school until 08:30 shows from 07:30), in the green-orange-red-purple time-left colours. The icon
  sits on the slot itself so the countdown stays visible

## 0.10.0

- Test runs can pretend another time ("As if it is", e.g. tomorrow 07:00): the TV shows the planner
  for that day and time and the clock runs on from there. The preview follows the chosen time too.
  Also via the `frame_dayplanner` event: `at: "07:00"` or `at: "2026-11-16T07:00"`

## 0.9.4

- The outer ring always shows only the coming 60 minutes; a long prep time just switches the
  planner on earlier (no longer an exception on the ring)

## 0.9.3

- The outer ring only shows events and slots that start within the next 60 minutes (or are running).
  Events with a longer prep time (`leave_before` + the schedule's prep time) appear that much earlier.
  Without anything on the ring the clock is drawn bigger

## 0.9.2

- Time rings are coloured by the minutes left until the deadline: green (> 15 min), orange (15-10),
  red (10-5), purple (last 5), blended smoothly. Used for slots on both rings, `leave_before`
  lead-ins and the slot label

## 0.9.1

- An event with `leave_before` is drawn once: during the hour of leaving it is on the minute band
  (green -> red until the start, the event icon at the start, then a short piece of the event)
  instead of also as a small arc on the hour ring

## 0.9.0

- Schedule: "Also show around events" (`schedule_events`, on by default) switches the planner on
  for timed events outside the schedule, from the prep time (`schedule_event_minutes`, default 30)
  before the time to leave / the start until the event ends

## 0.8.0

- New themes with a real texture: `paper-texture` (paper grain, fibres, soft clouds), `kraft`
  (brown paper) and `chalkboard`. The original `paper` theme is unchanged
- Day colours that would vanish into the background (e.g. dark weekend colours on a dark theme)
  are lightened automatically

## 0.7.3

- Hidden figure follows the theme by default (drawn in the theme's ink colour); the old default red
  `#e0453a` is treated as "follow the theme", any other colour is kept

## 0.7.2

- Sums never use 0 (no more `9 + 0`), numbers are spread evenly, tables start at 2

## 0.7.1

- Events with `leave_before` also get the minute band (from the time to leave until the start) and a
  "…: vertrekken" label with countdown below the clock, like time slots
- Time-left colours run green -> yellow -> orange -> red (brighter in between)

## 0.7.0

- Events: `leave_before` (minutes). The clock shows a green -> orange -> red lead-in from the
  time to leave until the event starts, followed by the event's own arc

## 0.6.0

- Colour emoji as icons (~1900, e.g. 🐒 🦒 ⚽ 🎂) for events, slots, icon rules and the hidden figure
- Icon search covers Material Design Icons and emoji, in English and Dutch (aap, fiets, verjaardag …)

## 0.5.1

- An event / slot icon can be a letter, number or word (e.g. `A`, `3`, `GYM`); `mdi:...` stays an icon

## 0.5.0

- Settings tab on the Dayplanner page with pickers: icon search with previews (Dutch words work too),
  day toggles, time and date pickers, weather / calendar entity dropdowns, colour pickers
- Live preview of unsaved settings; saving stores them in the add-on configuration and applies them without restart
- Events can repeat weekly, monthly (`monthly 15`, `monthly 1st wed`, `monthly last fri`), yearly, or happen once
- Settings are validated with clear error messages

## 0.4.2

- Week strip always shows the upcoming days: tiles keep the monday / sunday order,
  each shows the next occurrence of that day (no past days)
- Hidden figure only hides in empty space, never on text, tiles, panels or the clock

## 0.4.1

- Slot on the minute scale runs green -> orange -> red to show the time left (`clock_slot_gradient`)
- Removed "nu!" from the slot label

## 0.4.0

- `week_start` setting for the week strip: monday (default), sunday or today on top

## 0.3.2

- Past weather periods use all history updates (temperature changes too), not only condition changes
- Hidden figure picks a calm spot instead of covering text
- Clock only reserves the outer ring when there are arcs to draw (bigger clock otherwise)
- Upload lead time adapts to the measured upload duration

## 0.3.1

- Weather periods that have already passed are filled from Home Assistant history
- Read the Supervisor token from the s6 container environment if it is not in the process environment
- Log a warning when there is no connection to Home Assistant

## 0.3.0

- Clock slots are drawn on the minute scale during their own hour; the dial
  only shows the current AM/PM half (24h based)
- Removed the minutes-left wedge (replaced by the minute band)
- Day name on the colour of the day (`day_background`), text colour picked for readability everywhere
- Week strip starts with today on top
- Weather: works with daily / twice-daily forecasts too; weather check on the Dayplanner page

## 0.2.0

- Clock time slots with label (e.g. *Naar school*), countdown and coloured minutes left
- Hidden figure: a new spot every day, icon or your own picture from /share

## 0.1.0

- First version: modules day, date, clock, time, weather, events, sum, word, week, spacer, line
- Schedule, test runs, restore previous art, cleanup of uploaded images
- Portrait and landscape layouts
- Holidays, HA calendars with word filters and icon rules
- Ingress UI with live preview, `frame_dayplanner` event and status sensor
