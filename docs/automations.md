<!-- SPDX-License-Identifier: Apache-2.0 -->
# Automations and use cases

[← Back to the README](../README.md)

* **River level dashboard.** Paste one of the ready views in
  [`examples/`](../examples) (see the [examples gallery](../examples/README.md)): a table of the stations of
  the river with level, status, age and trend, plus 24-hour and 72-hour charts
  against the alert thresholds.
* **Threshold notifications.** A notification that is sent only when the river
  has stayed above an alert threshold for a while and the data is recent, and
  that says when it is back below. The first trigger fires when the Status
  sensor of a station has been `g1_g2`, `g2_g3` or `above_g3` for
  `confirm_minutes` (default 20) **and** the measurement is not older than 90
  minutes; the second when it has been `below_g1` for as long, under the same
  age condition. A helper (`input_boolean.vicenza_river_alert_sent`, create it in
  *Settings → Devices & services → Helpers*) remembers that an alert was sent, so
  the "back below" message is sent only after one:

  ```yaml
  automation:
    - alias: River level alert with confirmation
      mode: queued
      max: 5
      trigger_variables:
        e: sensor.bacchiglione_a_vicenza_status
        confirm_minutes: 20
      variables:
        # same entity as above: trigger_variables are not visible to the actions
        e: sensor.bacchiglione_a_vicenza_status
      triggers:
        - trigger: template
          id: above
          value_template: >-
            {% set observed = state_attr(e, 'source_observed_at') %}
            {{ states(e) in ['g1_g2', 'g2_g3', 'above_g3']
               and state_attr(e, 'quality') == 'valid'
               and observed is not none
               and (now() - as_datetime(observed)).total_seconds() <= 90 * 60 }}
          for:
            minutes: "{{ confirm_minutes }}"
        - trigger: template
          id: below
          value_template: >-
            {% set observed = state_attr(e, 'source_observed_at') %}
            {{ is_state(e, 'below_g1')
               and state_attr(e, 'quality') == 'valid'
               and observed is not none
               and (now() - as_datetime(observed)).total_seconds() <= 90 * 60 }}
          for:
            minutes: "{{ confirm_minutes }}"
      actions:
        - variables:
            name: "{{ state_attr(e, 'station_name') }}"
            level: "{{ state_attr(e, 'level_m') }}"
            trend: "{{ state_attr(e, 'trend') }}"
            observed_at: >-
              {{ as_datetime(state_attr(e, 'source_observed_at'))
                 | as_local | string | truncate(16, True, '') }}
        - choose:
            - conditions: "{{ trigger.id == 'above' }}"
              sequence:
                - action: input_boolean.turn_on
                  target:
                    entity_id: input_boolean.vicenza_river_alert_sent
                - action: notify.mobile_app_phone
                  data:
                    title: "{{ name }}"
                    message: >-
                      {% set band = states(e) %}
                      {% set limit = {'g1_g2': 'guardia1_m', 'g2_g3': 'guardia2_m',
                                      'above_g3': 'guardia3_m'}[band] %}
                      {% set label = {'g1_g2': 'G1', 'g2_g3': 'G2',
                                      'above_g3': 'G3'}[band] %}
                      Level {{ level }} m, above alert threshold {{ label }}
                      ({{ state_attr(e, limit) }} m), trend {{ trend }}.
                      Observed at {{ observed_at }}.
            - conditions:
                - "{{ trigger.id == 'below' }}"
                - condition: state
                  entity_id: input_boolean.vicenza_river_alert_sent
                  state: "on"
              sequence:
                - action: input_boolean.turn_off
                  target:
                    entity_id: input_boolean.vicenza_river_alert_sent
                - action: notify.mobile_app_phone
                  data:
                    title: "{{ name }}"
                    message: >-
                      Level back below the first alert threshold:
                      {{ level }} m, trend {{ trend }}. Observed at {{ observed_at }}.
  ```

  How it avoids false alarms and stale data:

  * Each trigger is a template that is true only while the band is right *and*
    the age of the measurement is acceptable. The age is computed from
    `source_observed_at`, not read from `age_minutes`, so the example does not
    depend on that attribute. `stale`, `missing`, `no_thresholds` and
    `unavailable` are never in the list, and a reading older than 90 minutes makes
    the template false. The `quality` attribute must also be `valid`: when the
    latest sample of the source file is invalid (`quality` is
    `last_sample_invalid`, the level then being the previous valid reading) the
    template is false and nothing is sent.
  * `for` starts when the template turns true and is cancelled when it turns
    false, so a brief excursion over a threshold, a station that stops publishing
    or a switch to `stale` sends nothing. Because the whole condition is in one
    template, the example does not rely on whether a change of attributes only
    (the Status sensor updates its attributes at every poll) restarts a `for`
    timer on a state trigger.
  * Changing band while above (for example `g1_g2` to `g2_g3`) does not send a
    second message: the message gives the band reached when the confirmation
    time ended. To be told about escalations as well, add a trigger per band.
  * `mode: queued` keeps both messages if the "above" and "below" triggers fire
    close together, which `single` would drop (with a log warning); the actions
    are short, so the queue never grows. `restart` is not suitable because it
    would cut a notification that is being sent.

  The Status entity is written twice, as `e` in `trigger_variables` (used by the
  triggers) and in `variables` (used by the actions): Home Assistant does not pass
  trigger variables on to the actions. Its ID depends on the station name; the `confirm_minutes` and 90-minute
  values can be changed. This is not an official warning service: refer to ARPAV
  and Civil Protection.
* **Rainfall context notification with hysteresis.** A message when the rain
  measured at a weather station over the last 3 hours reaches a threshold, and
  one when it has been back low for a while: at most one of each per episode. It
  is context for reading the river levels, **not a warning**: the value is a
  point measurement at the station, not the rain over a basin, and the data are
  automatic and not validated by ARPAV. Thresholds depend on the place: the
  20 mm to start and 10 mm to stop (half) below are an example to replace. One
  rule of the [rainfall totals](weather.md#rainfall-totals) matters here: the
  total is `unknown` when any sample of its window is missing, and `unknown` is
  **never** a reason to say the episode is over: it only means the station could
  not be counted for a moment. The example stays in its state until a complete
  total at or below the lower threshold has lasted 30 minutes.

  Create the helper `input_boolean.rain_context_active` (*Settings → Devices &
  services → Helpers*): it remembers that a message was sent, also across
  restarts, so the "back low" message comes only after one.

  ```yaml
  automation:
    - alias: Rainfall context at the station
      mode: queued
      max: 5
      trigger_variables:
        e: sensor.arpa_veneto_weather_cumulative_precipitation_last_3_hours_in_legnaro_padova
        on_mm: 20
        off_mm: 10
      variables:
        # same values as above: trigger_variables are not visible to the actions
        e: sensor.arpa_veneto_weather_cumulative_precipitation_last_3_hours_in_legnaro_padova
        on_mm: 20
        off_mm: 10
        # the same two tests as the template triggers, for the run after a start
        is_high: >-
          {{ is_number(states(e))
             and states(e) | float >= on_mm
             and state_attr(e, 'coverage') == 1
             and (state_attr(e, 'age_minutes') | int(999)) <= 60 }}
        is_low: "{{ is_number(states(e)) and states(e) | float <= off_mm }}"
      triggers:
        # a template trigger arms only if its template is false when the
        # automation is attached, and that happens after a start or a reload,
        # when the total is already a number: these two re-check the state
        - trigger: homeassistant
          event: start
          id: sync
        - trigger: event
          event_type: automation_reloaded
          id: sync
        - trigger: template
          id: high
          value_template: >-
            {{ is_number(states(e))
               and states(e) | float >= on_mm
               and state_attr(e, 'coverage') == 1
               and (state_attr(e, 'age_minutes') | int(999)) <= 60 }}
        - trigger: template
          id: low
          # unknown or unavailable make the template false: the 30 minutes
          # start again, a missing value never closes the episode
          value_template: "{{ is_number(states(e)) and states(e) | float <= off_mm }}"
          for:
            minutes: 30
      actions:
        - variables:
            name: "{{ state_attr(e, 'source_name') }}"
            since: >-
              {{ as_datetime(state_attr(e, 'window_start')) | as_local
                 | string | truncate(16, True, '') }}
            until: >-
              {{ as_datetime(state_attr(e, 'window_end')) | as_local
                 | string | truncate(16, True, '') }}
        - choose:
            - conditions:
                - "{{ trigger.id == 'high' or (trigger.id == 'sync' and is_high) }}"
                - condition: state
                  entity_id: input_boolean.rain_context_active
                  state: "off"
              sequence:
                - action: input_boolean.turn_on
                  target:
                    entity_id: input_boolean.rain_context_active
                - action: notify.mobile_app_phone
                  data:
                    title: "Accumulated rain at the station {{ name }}"
                    message: >-
                      {{ states(e) }} mm in 3 hours (from {{ since }} to {{ until }}),
                      above the {{ on_mm }} mm threshold. Point measurement at the
                      station, not the rain over the basin. Complete data
                      (coverage {{ state_attr(e, 'coverage') }}), last sample
                      {{ state_attr(e, 'age_minutes') }} minutes old; automatic
                      data, not validated by ARPAV.
            - conditions:
                - "{{ trigger.id == 'low' or (trigger.id == 'sync' and is_low) }}"
                - condition: state
                  entity_id: input_boolean.rain_context_active
                  state: "on"
              sequence:
                - action: input_boolean.turn_off
                  target:
                    entity_id: input_boolean.rain_context_active
                - action: notify.mobile_app_phone
                  data:
                    title: "Accumulated rain at the station {{ name }}"
                    message: >-
                      Back to {{ states(e) }} mm in 3 hours (from {{ since }} to
                      {{ until }}), at or below {{ off_mm }} mm for 30 minutes.
  ```

  How it avoids false alarms and flickering:

  * The two thresholds are apart (20 and 10 mm), so a total hovering around one
    value does not send a message each time, and the "back low" trigger also
    needs 30 minutes (`for`).
  * `high` needs a number, `coverage` equal to 1 and a last sample no older than
    60 minutes (the state is already `unknown` after 90). An incomplete window
    never starts an episode; `partial_sum` is deliberately not used, since it is
    a lower bound, good to show but not to decide on.
  * The helper makes the messages alternate: `high` is ignored while it is on and
    `low` while it is off, so an episode gives one message at the start and one at
    the end. The `sync` run (Home Assistant start, automation reload) puts the
    helper right if the total crossed a threshold while the automation was not
    running (it does not wait the 30 minutes: it only closes an episode that
    is already low). Start and reload are covered by a test; **to be verified** is the
    case of a start before the station entity exists (then `sync` does nothing
    and the next crossing is handled normally).
  * `mode: queued` keeps both messages if the two triggers fire close together;
    the actions are short. `restart` would cut a message being sent.

  The values are repeated in `variables` for the same reason as in the river
  example. The entity ID depends on your language and station name (here the
  English name "Cumulative precipitation last 3 hours in Legnaro, Padova"; in
  Italian "Precipitazioni cumulative ultime 3h a …"): use yours.

  **Variant without a helper**: a template binary sensor with `delay_on` and
  `delay_off` holds the state, and an automation reacts to its changes. Put the
  sensor in your template configuration:

  ```yaml
  template:
    - binary_sensor:
        - name: Rain context active
          unique_id: rain_context_active
          delay_on:
            minutes: 5
          delay_off:
            minutes: 30
          state: >-
            {% set e = 'sensor.arpa_veneto_weather_cumulative_precipitation_last_3_hours_in_legnaro_padova' %}
            {% if not is_number(states(e)) %}
              {# unknown: never a reset, the sensor keeps what it was #}
              {{ this.state == 'on' }}
            {% elif states(e) | float >= 20 and state_attr(e, 'coverage') == 1 %}
              true
            {% elif states(e) | float <= 10 %}
              false
            {% else %}
              {{ this.state == 'on' }}
            {% endif %}
  ```

  ```yaml
  automation:
    - alias: Rainfall context at the station (binary sensor)
      mode: queued
      triggers:
        - trigger: state
          entity_id: binary_sensor.rain_context_active
          from: ["on", "off"]
          to: ["on", "off"]
      actions:
        - action: notify.mobile_app_phone
          data:
            title: Accumulated rain at the station
            message: >-
              {% set e = 'sensor.arpa_veneto_weather_cumulative_precipitation_last_3_hours_in_legnaro_padova' %}
              {% if trigger.to_state.state == 'on' %}
                {{ states(e) }} mm in 3 hours at the station
                {{ state_attr(e, 'source_name') }}, from
                {{ as_datetime(state_attr(e, 'window_start')) | as_local | string | truncate(16, True, '') }} to
                {{ as_datetime(state_attr(e, 'window_end')) | as_local | string | truncate(16, True, '') }}
                (point measurement, not the basin),
                coverage {{ state_attr(e, 'coverage') }}, automatic data not validated by ARPAV.
              {% else %}
                The rain at the station {{ state_attr(e, 'source_name') }} is back low.
              {% endif %}
  ```

  Differences: no helper to create; `delay_on` (5 minutes here) also delays the
  start. A template binary sensor restores its last state (on or off) after a
  restart, but it is then evaluated again and its delays start again, so what
  Home Assistant does with the notification after a restart in the middle of an
  episode (a repeated start message, or none) is **to be verified** on an
  instance; the helper version above re-checks the state with `sync`. This is not an official warning service:
  refer to ARPAV and Civil Protection.
* **Moon phase next to the river levels.** Add Home Assistant's built-in
  [Moon integration](https://www.home-assistant.io/integrations/moon/)
  (*Settings → Devices & services → Add integration → Moon*) and put its sensor
  in the same view as the river tables, for example with a card in the view next
  to them:

  ```yaml
  type: tile
  entity: sensor.moon_phase
  name: Moon phase
  ```

  The entity ID may differ on your installation. This only shows the phase of
  the moon: the **astronomical tide** is a different source and this integration
  does not provide it.
* **History import.** Recover the hourly statistics of the days the installation
  was offline, or fill the history right after installing, with the
  `arpav_meteo_idro.archive_hydro_history` action (see [Completing the level history](../docs/rivers.md#completing-the-level-history)): the water level then shows up in the statistics graph and in
  history charts.
