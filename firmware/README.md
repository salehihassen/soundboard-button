# Soundboard button firmware (ESP32-S3, ESP-IDF)

Press the button briefly and a random MP3 from `sounds/` plays. Press it
briefly again while it plays and it stops. Hold it for 500 ms and
`favorite.mp3` plays, even in the middle of another sound.

> **Status: built and host-tested only. It has not run on hardware yet.**
> Host unit tests cover the logic in `components/sb_core`, and the firmware
> builds with zero warnings in project code. Nothing below has been tested on
> a board: SD mount/scan, MP3 decode, I2S output, the LED, CC sensing,
> watchdog behaviour and latency. That includes the Rev 0 breadboard. Treat
> each statement about runtime behaviour as design intent until the bench
> procedure below has been run and its results recorded.

## Layout

```
firmware/
├── CMakeLists.txt              ESP-IDF project (MINIMAL_BUILD: no Wi-Fi/BT/802.15.4 components)
├── sdkconfig.defaults          target, 8 MB flash, octal PSRAM, 1 kHz tick, FAT LFN/UTF-8, WDT
├── sdkconfig.defaults.rev0     overlay for the breadboard (fixed power class, no card detect)
├── dependencies.lock           component manager lock (commit this)
├── main/
│   ├── idf_component.yml       pinned components
│   ├── Kconfig.projbuild       "Soundboard" menu (card detect, power policy, volume, ...)
│   ├── pinmap.h                GENERATED from hardware/pinmap.json, do not edit
│   ├── main.c                  init order, amp rail enable
│   ├── board.c/.h              GPIO: button, LED, card detect, amp sequencing
│   ├── input.c/.h              1 ms button polling task -> gestures
│   ├── player.c/.h             latest-wins request slot, card lifecycle, decode loop
│   ├── storage.c/.h            SPI SD mount (read-only use), FatFs directory scan
│   ├── audio_out.c/.h          I2S std driver to the MAX98357A
│   ├── power_sense.c/.h        CC1/CC2 ADC -> volume cap
│   ├── led.c/.h                LED pattern task (also renders the button lamp)
│   └── lamp.c/.h               arcade button lamp: LEDC PWM on GPIO16
└── components/sb_core/         portable C: no ESP-IDF includes, also compiled by tests/
    ├── sb_gesture      debounce + short/long recognition
    ├── sb_random       uniform pick, no immediate repeat, injected RNG
    ├── sb_index        bounded *.mp3 index and filename filter
    ├── sb_led          LED pattern definitions
    ├── sb_lamp         button lamp fades (perceived level -> gamma-2 PWM duty)
    ├── sb_power        USB Type-C CC thresholds -> source class -> volume cap
    ├── sb_audio        sample-rate plan, x2/x4 upsampler, downmix, gain, decode guard
    └── sb_controller   request slot + gesture/card/index -> action decision
```

### Pinned versions

| Item | Version | Notes |
|---|---|---|
| ESP-IDF | v5.5.2 | from `nix develop` (mirrexagon/nixpkgs-esp-dev, locked in `flake.lock`) |
| `espressif/esp_audio_codec` | ==2.6.2 | prebuilt MP3 decoder plus its "simple decoder" parser API. Licence: *Espressif Modified MIT*, which allows use only with Espressif chips. Fine here, but it means the firmware is not fully open source. |

The firmware uses the decoder directly: `esp_mp3_dec_register()` and
`esp_audio_simple_dec_*`. It does not use `esp_player`, which would add board
abstraction layers this design doesn't need. This firmware contains no
MP3 decoder code of its own.

## Architecture

```
input task (core 0, prio 23, 1 ms)            led task (core 0, 10 ms)
  sb_gesture_update(raw, now_ms)                 renders sb_led pattern
        │ SHORT/LONG                                     ▲ base/flash
        ▼                                                │
  player_post()  ──►  single-slot latest-wins mailbox ──►  player task (core 1, prio 5)
                      (overwrite, never queue)              │ card detect / mount / scan / unmount
                                                            │ sb_controller_decide()
                                                            │ fopen ─► fread 4 KiB ─► esp_audio_simple_dec_process
                                                            │ downmix ─► upsample ─► gain ─► i2s_channel_write
                                                            └ checks the slot after every 240-sample write
```

- **Input stays responsive.** The button task only samples a GPIO and
  timestamps the reading (`esp_timer`). It never logs or touches the card,
  so the console, card I/O and decoding can't delay it. It runs on core 0
  and decoding runs on core 1.
- **Gestures.** Both edges are debounced at 20 ms. Each accepted edge is
  timestamped at the start of its stable run, so the hold time measures the
  physical press.
  - A release before 500 ms emits **SHORT** once the release is debounced.
  - At 500 ms held, **LONG** is emitted once, without waiting for release.
  - Releasing after a LONG emits nothing, and the down edge never emits
    anything.
  - A button already held at boot is ignored until it is released.
- **Latest wins.** A gesture overwrites any request that has not been taken
  yet. While a file plays, the player checks the slot after every I2S block
  (about 5 ms of audio). A pending request stops the file: the amp is muted
  (SD_MODE low), the file and decoder are closed, and one full DMA ring of
  zeros is pushed so the next start can't play stale samples. Then the newest
  request is taken, never an older one.
- **Short press stops.** If the request that stopped the file was a SHORT,
  nothing new plays (`SB_SHORT_PRESS_STOPS`, default on), so two taps skip
  to a new sound. A LONG still switches straight to the favorite. A SHORT
  that lands before the file produced any audio (slow open, large ID3 tag)
  picks a new sound instead, as if idle. With the option off, a SHORT
  interrupts with a new random sound.
- **Serialised card access.** The player task does every mount, scan, open
  and read, so filesystem access and the playback lifecycle are serialised
  in one task.
- **Read-only.** The firmware opens files only with `"rb"`, scans with
  `f_opendir`/`f_readdir`/`f_stat`, and mounts with
  `format_if_mount_failed = false`. FatFs itself is not compiled read-only,
  because ESP-IDF has no such option, but no write API is ever called.
- **Index.** Holds up to 1000 entries of up to 255 UTF-8 bytes each. That is
  256 KiB in PSRAM; without PSRAM the capacity halves until the allocation
  fits.
  - Included: regular files in `sounds/` ending in `.mp3` in any case.
  - Skipped: names starting with `.` (this covers macOS `._*` files), files
    with the FAT hidden or system attribute, and directories.
  - The list is sorted by name.
  - A scan examines at most 10 000 directory entries.
- **Random selection.** Picks are uniform over the indexed files, using
  `esp_random()` with rejection sampling.
  - The previous pick is excluded whenever there is more than one file.
  - The favorite is never in the random pool.
  - A missing favorite gives the error blink, never a random sound.
- **MP3 → I2S.** Output is 16-bit Philips stereo with no MCLK. The mono
  downmix goes into both slots. The pinmap note says SD_MODE high means left
  channel, so both slots carry the same signal.
  - Sample rates: the MAX98357A accepts only 8/16/32/44.1/48/88.2/96 kHz. For
    22.05/24 kHz files the firmware upsamples ×2 and for 11.025/12 kHz ×4
    (linear interpolation, `sb_audio`). Any other rate gets the decode-error
    blink.
  - Rate changes: the I2S channel is disabled, its clock reconfigured and it
    is re-enabled while the amp is muted. BCLK and LRCLK therefore always
    stop and start together.
  - Idle: the channel keeps running with auto-cleared zeros.
- **Amplifier sequencing.**
  - Reset: external pulldowns hold AMP_PWR_EN (GPIO15) and AMP_SD (GPIO7)
    low.
  - Boot: `board_init` drives both low. After `SB_AMP_POWER_DELAY_MS`
    (default 250 ms) AMP_PWR_EN goes high.
  - Playback: SD_MODE goes high only for playback, and at least 5 ms after
    the rail came up, so SD_MODE never exceeds the amp's VDD.
  - Power-down: SD_MODE goes low first, then AMP_PWR_EN.
- **Volume and power policy.** `power_sense` reads CC1/CC2 (GPIO1/2, ADC1,
  12 dB attenuation, curve-fitting calibration) before every sound. The
  higher of the two is classified by `sb_power`:

  | Reading | Class |
  |---|---|
  | < 200 mV | unknown → treated as default |
  | 200–659 mV | default USB |
  | 660–1229 mV | 1.5 A |
  | ≥ 1230 mV | 3.0 A |

  The class sets the Q15 gain cap: default −12 dB, 1.5 A −6 dB,
  3.0 A ≈ −1.9 dB. `SB_VOLUME_PERCENT` then scales that cap. **The caps are
  provisional.** They have not been checked against measured supply current.
- **Error handling.** Bounded retries for corrupt or unsupported files: the
  file is abandoned after 16 consecutive decoder errors, or after 512 KiB of
  input that produced no PCM. That limit leaves room for large ID3 cover
  art. Other cases:
  - A file that produces no audio at all gets the decode-error blink and is
    skipped.
  - Nothing ever calls `abort()` or reboots on a playback or card error.
  - Init failures are logged and the firmware keeps running, so it can't
    fall into a reboot loop.
- **Watchdog.** The task WDT is set to 10 s with panic enabled. The player
  task subscribes and feeds the WDT per read chunk. It unsubscribes during
  mount and scan, so a slow card can't trigger a reset and then a reboot
  loop.
- **No radios.** Nothing initialises Wi-Fi, Bluetooth or 802.15.4.
  `MINIMAL_BUILD` keeps those components out of the build, and the ELF has
  no `esp_wifi_init`, `esp_bt_controller_init` or PHY init symbols.

### Card detect and recovery

`menuconfig → Soundboard → microSD card-detect switch`:

- **Active low** (default; Rev 1 assumption, Hirose DM3AT polarity is still
  **unverified**), **active high**, or **not used**.
- With detect enabled:
  - The level is debounced over 150 ms.
  - Insertion triggers mount and rescan. If the mount fails it is retried up
    to 3 times, every `SB_CARD_REMOUNT_INTERVAL_MS`, then the card stays in
    *card error* until it is re-inserted.
  - Removal stops playback immediately and unmounts the card.
- With detect disabled:
  - While no card is mounted, a mount is tried every 3 s.
  - A failed open or read is followed by a CMD13 status check. If the card
    doesn't answer, it is unmounted and the firmware returns to periodic
    mount attempts.
  - A card removed while idle is only noticed on the next press: that press
    gives the decode-error blink and later presses recover.

Hot insertion is not validated. Until supply droop on insertion has been
measured (see the handoff), insert or remove the card only with the board
unpowered, or reboot after swapping cards.

## LED patterns

On/off times in ms. Error codes are N blinks (200 on / 200 off), then a
1 s gap.

| Pattern | Meaning | Shown |
|---|---|---|
| fast blink 100/100 | booting, mounting, scanning | while busy |
| solid on | ready | idle with a mounted card |
| blink 400/100 | playing | during playback |
| 1 blink, repeating | no card (with detect disabled: no card *or* unmountable card) | persistent |
| 5 blinks, repeating | card inserted but mount/scan failed (detect enabled) | persistent until re-insert |
| 2 blinks ×2 | empty folder: short press with no eligible files in `sounds/` (also shown once after a scan finds none) | one-shot |
| 3 blinks ×2 | favorite missing: long press without `favorite.mp3` | one-shot |
| 4 blinks ×2 | decode error: corrupt, empty, unsupported or unreadable file | one-shot |

The definitions live in `components/sb_core/src/sb_led.c` and unit tests
check them.

## Arcade button lamp (J5)

The lamp in a lit arcade button lights while a sound plays and fades out
after it ends. A new press during the fade-out starts from the current
brightness, so the lamp never flickers. When the card has been indexed, the
lamp gives one short flash ("ready"). The status LED codes above are
unchanged. Errors show only on the status LED.

Settings are under `idf.py menuconfig` → Soundboard → Arcade button lamp:

| Setting | Default | Use |
|---|---|---|
| `SB_LAMP_MAX_PERCENT` | 100 | brightness while playing; lower it to tame an over-bright bulb without changing parts |
| `SB_LAMP_IDLE_PERCENT` | 0 | 0 = off between sounds; ~10 = dim glow when idle |
| `SB_LAMP_FADE_IN_MS` / `SB_LAMP_FADE_OUT_MS` | 30 / 400 | fade times |
| `SB_LAMP_READY_PULSE_MS` | 150 | "card ready" flash, 0 = off |
| `SB_LAMP_PWM_HZ` | 5000 | PWM frequency. If a bulb with its own driver chip dims badly, set brightness to 100 % so the lamp is only ever fully on or off |
| `SB_LAMP_ENABLE` | y | disable to leave GPIO16 unused |

Brightness is perceived brightness. The PWM duty follows a gamma-2 curve, so
50 % brightness means 25 % duty, which is also about 25 % of the lamp current.
The lamp's voltage and series resistor are set in hardware; see
`hardware/SPEC.md` → "Arcade button lamp".

## Card layout

FAT32 (microSD/SDHC). exFAT is not supported.

```
/favorite.mp3              long-press sound (optional; absence -> 3-blink error)
/sounds/*.mp3              random pool (≤1000 files, names ≤255 bytes, spaces OK)
```

Supported, pending bench confirmation: MPEG-1/2/2.5 Layer III, CBR or VBR,
mono or stereo, at 44.1/48 kHz (also 8–32 kHz with upsampling where needed).
Other formats are untested.

Synthetic, licence-clean fixtures (sine tones, every mono/stereo × rate ×
CBR/VBR combination, 22.05/12 kHz files, a long name with spaces, an
upper-case extension, a hidden file, corrupt/damaged/empty files, a
directory named `*.mp3`, a 10 s tone for interruption tests, and the
favorite):

```bash
nix develop .#test --command scripts/make_test_card.sh /tmp/sbcard        # with favorite
nix develop .#test --command scripts/make_test_card.sh --no-favorite /tmp/sbcard-nofav
# then copy the directory *contents* to the card root, e.g.:
cp -r /tmp/sbcard/. /run/media/$USER/SBCARD/ && sync
```

`TEST_CARD.txt` on the card lists what to expect.

## Build, flash, monitor

```bash
nix develop                      # ESP-IDF v5.5.2 + tools (IDF_PATH set)
cd firmware
idf.py set-target esp32s3 build  # set-target only needed once / after a clean
idf.py -p /dev/ttyACM0 flash monitor     # native USB (GPIO19/20); Ctrl-] exits monitor
```

Rev 0 breadboard build, with the `sdkconfig.defaults.rev0` overlay in a
separate build directory:

```bash
idf.py -B build-rev0 -D SDKCONFIG=build-rev0/sdkconfig \
       -D SDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.defaults.rev0" set-target esp32s3 build
idf.py -B build-rev0 -p /dev/ttyACM0 flash monitor
```

If the board doesn't enumerate, hold BOOT, tap RESET (EN) and release BOOT
to enter the ROM download mode, then flash.

**pinmap.h** is generated:

```bash
scripts/gen_pinmap_header.py           # regenerate after editing hardware/pinmap.json
scripts/gen_pinmap_header.py --check   # exit 1 if stale
```

The firmware CMake configure step and the `pinmap_header_fresh` host test
both run `--check` and fail when the header is stale. Only pin numbers,
directions and active levels go into the header, so editing a note in the
JSON doesn't make it stale.

**Host tests** cover `sb_core`. They use plain C with a small built-in
harness and need no network:

```bash
nix develop .#test --command bash -c \
  'cmake -S tests -B tests/build -G Ninja && cmake --build tests/build && ctest --test-dir tests/build --output-on-failure'
```

They build with `-Wall -Wextra -Wpedantic -Wshadow -Wconversion -Werror`
and ASan+UBSan; pass `-DSB_SANITIZE=OFF` to build without the sanitizers.

## Rev 0 breadboard wiring

These are the ESP32-S3-DevKitC-1 GPIO numbers from `hardware/pinmap.json`.
Use an N8R8 DevKitC-1 if you can. Variants without PSRAM still boot, but the
index shrinks. Don't use GPIO26–32 or 35–37 (flash/PSRAM) or the
GPIO0/3/45/46 straps.

| Signal (pinmap) | DevKitC-1 pin | Breakout pin | Notes |
|---|---|---|---|
| I2S_BCLK | GPIO4 | MAX98357A **BCLK** | |
| I2S_LRCLK | GPIO5 | MAX98357A **LRC** | |
| I2S_DOUT | GPIO6 | MAX98357A **DIN** | |
| AMP_SD | GPIO7 | MAX98357A **SD** | add a 1 kΩ series resistor as on Rev 1. High (3.3 V) = left channel; the firmware puts the same audio in both slots |
| AMP_PWR_EN | GPIO15 | — | no load switch on Rev 0; leave open (or put an LED + 1 kΩ on it to watch the sequencing) |
| — | 5V | MAX98357A **Vin** | USB 5 V. Leave **GAIN** open (9 dB) to start |
| — | GND | MAX98357A **GND** | |
| — | — | MAX98357A **+ / −** | speaker, 4 Ω ≥3 W. Bridge-tied output: never ground either terminal or connect a grounded scope clip |
| SD_SCK | GPIO12 | microSD **CLK/SCK** | keep the wires short (<10 cm) |
| SD_MOSI | GPIO11 | microSD **SI/MOSI/DI** | |
| SD_MISO | GPIO13 | microSD **SO/MISO/DO** | |
| SD_CS | GPIO10 | microSD **CS** | |
| SD_DET | GPIO14 | microSD **DET/CD** (if present) | check the breakout's polarity and set Kconfig to match. The rev0 overlay disables detect |
| — | 3V3 | microSD **3V/VCC** | **3.3 V-only breakout**: no 5 V on the card or on any GPIO |
| — | GND | microSD **GND** | |
| BUTTON | GPIO8 | push button to GND | internal pull-up enabled; optional 10 kΩ to 3V3 and 100 nF to GND for long leads |
| LED | GPIO9 | 330 Ω → LED anode, cathode → GND | active high. The onboard RGB LED is not used |
| BTN_LED | GPIO16 | 100 Ω → gate of a logic-level N-MOSFET (e.g. AO3400A); 100 kΩ gate→GND; lamp between 5V and drain | optional button lamp. Never drive a lamp straight from the GPIO |
| CC1_SENSE / CC2_SENSE | GPIO1 / GPIO2 | — | not wired on Rev 0 (the DevKitC-1 doesn't expose CC); the rev0 overlay fixes the power class to *default* |
| USB_DN / USB_DP | GPIO19 / GPIO20 | DevKitC "USB" connector | flashing + console (`/dev/ttyACM0`) |

Power the breadboard from the DevKitC-1 **USB** (native) port. On the
default power class, volume is capped at −12 dB, which is meant to stay
within a PC port's budget. That has not been measured.

## Bench test procedure (not yet run)

Record the results with the date, board, card (brand, size, class) and
supply (PC port or charger model). The firmware logs
`first audio after N ms`, measured from the start of file open. The full
latency target (button release → sound) needs a scope or logic analyser on
BUTTON and I2S DIN/SD_MODE.

1. **Boot without a card.** The LED should do a fast blink, then the
   repeating 1-blink pattern. A short or long press should flash the no-card
   code, and nothing should crash.
2. **Boot with the test card.** The LED should go solid within 2 s (target).
   The log should read `scan: 12 sounds, favorite present` and list the
   ignored entries.
3. **Short press** (<0.5 s). A random tone plays, and the LED shows the
   playing pattern, then solid again. Play 100 sounds (let each finish, or
   double-tap to skip the long ones) and log the `play` lines: there should be no immediate repeats, and every eligible
   file should appear. The corrupt, damaged and empty files should each give
   a 4-blink and no reboot.
4. **Long press** (hold ≥0.5 s). The favorite chord should start at about
   500 ms while the button is still held. Releasing should do nothing.
5. **Interruption.** While `long_tone_220_10s.mp3` plays, short-press. It
   should stop cleanly, with no click or stale tail, and nothing new should
   play. Short-press again: a new sound starts. While a sound plays,
   long-press: the favorite should start at 500 ms. Mash the button rapidly:
   sounds alternate with silence, one change per recognised gesture, and
   none play late.
6. **Missing favorite.** Use the `--no-favorite` card and long-press. You
   should see a 3-blink and no random sound.
7. **Empty folder.** Use a card whose `sounds/` is empty or missing. A short
   press should give a 2-blink, and a long press should still play the
   favorite.
8. **Removal.** Pull the card during playback, but only once the
   insertion-droop check has passed. With detect enabled, playback should
   stop and the LED show the 1-blink pattern; re-insert and the card should
   be rescanned, then the LED go solid. With detect disabled, see the
   recovery notes above.
9. **Sample rates.** Play the 22.05 kHz and 12 kHz files (×2 and ×4
   upsampling). Check the pitch matches the file name (698/784 Hz) and that
   the log shows 44.1/48 kHz output.
10. **Power policy (Rev 1).** Log the CC mV readings and the class on a PC
    port, a 1.5 A source and a 3 A charger. Measure the 5 V current during
    the loudest playback against each class budget, then adjust the caps in
    `sb_power.h`.
11. **Soak.** Run 100 cold boots and 1000 playback events, and record any
    WDT or brownout resets (`rst:` reason in the log).
12. **Audio quality.** Check for pops at boot, at sound start/stop and on
    rate changes, for clipping at the normal volume, and for amp heating.

## Known limitations and open issues

- None of this has been run on hardware. The behaviour described above is
  untested on a real board.
- The Rev 1 card-detect polarity (Hirose DM3AT) is unverified. The Kconfig
  default is active-low.
- The volume caps are provisional and need current measurements.
- The latency numbers in the log cover only file open to first PCM. Gesture
  to sound must be measured externally.
- `esp_random()` without the RF subsystem is not cryptographically strong.
  That is fine for shuffling.
- With detect disabled, a card removed while idle is only detected on the
  next press.
- MP3s whose sample rate changes partway through a file are played at the
  first frame's rate.
