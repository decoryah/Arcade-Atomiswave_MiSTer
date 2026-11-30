# The 2D renderer's frame player: a first build for the board

Not a game core yet. This build has no CPU and no sound. It loads one frame captured from a game and has the 2D renderer
(`rtl/aw2d_lb.sv`, `rtl/aw2d_core.sv`, `rtl/aw2d_tex.sv`) draw it again and again, a field at every vertical blank, at
480i or 240p. It tests what exists so far on the real board: the list builder, the tile core, their use of the DDR3,
and the video output to a CRT and over HDMI.

What it does, in order:
1. The frame image (a `.awp` file) goes into DDR3 at 0x30000000.
2. The player reads the image's header and palette.
3. The list builder turns the frame's polygon stream (the words the game sent to the tile accelerator) into tile lists.
4. At every vertical blank the tile core draws a field into a frame buffer in DDR3.
5. The scan-out shows the frame buffer at 13.5 MHz pixels, 15.7 kHz lines. In 480i it applies the board's flicker
   filter (below) unless it is switched off.

`rtl/aw2d_sys.sv` is the player; `sim/aw2d/tb_sys.cpp` checks it in simulation, from the image to the video output.

## Putting it on the SD card

| What | Where on the SD card |
|---|---|
| `releases/atomiswave2d_<date>.rbf` (taken out of the tree on 2026-11-30: `git show f57dd60:releases/atomiswave2d_20261123b.rbf`) | anywhere the menu lists cores, for example `/media/fat/_Other/` |
| the frame images, `*.awp` | `/media/fat/games/Atomiswave2D/` |

The images are made from the profiler's frame dumps (`../work/awprof/tool`, `AWPROF_DUMP_AT`):

```
python3 tools/aw2d_player/mkimg.py ~/awprof/dumps/*.dump*.bin <out dir>
```

Each image is 9 MB. They hold the games' own graphics, so they stay with your ROMs and are never committed (`.gitignore`
has `*.awp`). The 58 frames captured so far (the 54 of nine games and four of Animal Basket) are converted in `../work/player_sd/games/Atomiswave2D/` (522 MB): copy that
folder to the SD card's `games/`.

## The menu

| Option | What it does |
|---|---|
| Load frame | Main_MiSTer copies the file straight into DDR3 at 0x30000000 and then tells the core it is there (`user_io_file_tx` with a load address, in Main_MiSTer's `user_io.cpp`): fast |
| Load frame (streamed) | always streams the file through the core (about 9 MB: some seconds) |
| Video: 480i / 240p | 480i draws each field's lines from the full 640×480 picture. 240p draws one field every frame, each line sampled between two of the picture's lines with the textures filtered vertically, so thin lines do not vanish. Changing it rebuilds the lists (a moment) |
| 480i fields: Normal / Swapped | which field carries the even lines. If 480i looks jagged on a CRT, try the other. On these still frames, most of them drawn with line-doubled art, the two look the same |
| 480i flicker filter: On / Off | On (the default) blends each line shown with the lines above and below, a quarter, a half and a quarter, as the board does in its 15 kHz mode: every game sets Holly's vertical filter to these weights (SCALER_CTL 0x401, Y_COEFF 0x8040, in all ten games' captured frames). Off shows the picture's lines as drawn: sharper, but a one-line detail then flickers at 30 Hz |
| HDMI deinterlace: Weave / Bob | how the scaler shows 480i over HDMI. The picture is still, so weave shows the full 480 lines |
| Diagnostics: On / Off | the squares at the bottom, below |

## What you should see

The captured frame, still, filling the screen as the game had it. The user LED is on while loading and then blinks: it
toggles with every 16 fields drawn.

## The diagnostic squares

The bottom 40 lines of each field show five rows of 32 squares, bit 31 at the left: green is 1, grey is 0.

| Row | Bits 31 … 0 |
|---|---|
| 0 | fields drawn [7:0] · fields late [7:0] · player state [3:0] (8 = drawing; 9 = the file is not a frame image) · lists built for 240p · image accepted · list builder dropped entries · tile core busy · DDR3 data read · DDR3 write taken · image loaded · drawing a field · flicker filter on · 000 |
| 1 | clocks the last field took to draw [23:0] (a field lasts 1,350,000) · 0 |
| 2 | clocks the list builder took [23:0] · 0 |
| 3 | the DDR3 arbiter [15:0] · lines shown before they were fetched [15:0] |
| 4 | the stream's length in words [23:0] · palette format [1:0] · 0 |

## On the board

The second build, `atomiswave2d_20261123b.rbf`, has the flicker filter and the fix for a second load (both below).
In the bench, all 58 frames are exact in 480i, 240p and filtered 480i (174 runs, no late field). The heaviest
filtered field takes 68% of a field (Samurai Shodown VI frame 3300), since the filter's extra reads slow the drawing a
little.

First test, 2026-11-23, with `atomiswave2d_20261123.rbf` on the owner's DE10-Nano and CRT: Samurai Shodown VI and Metal
Slug 6, frame 1500 of each, at 480i and 240p. Both pictures are right in both modes. The diagnostic squares, read from
the owner's photos:

| Frame, mode | Drawing a field (clocks) | Bench, DDR3 15% busy | List builder (clocks) | Bench | Late fields, late lines |
|---|---|---|---|---|---|
| samsptk 1500, 480i | about 495,600 (37% of a field) | 585,809 | 96,771 | 93,207 | 0, 0 |
| samsptk 1500, 240p | about 495,600 | 591,189 | 95,043 | 93,195 | 0, 0 |
| mslug6 1500, 480i | about 367,850 (27%) | 412,785 | 14,444 | 13,607 | 0, 0 |
| mslug6 1500, 240p | about 368,290 | 413,155 | 14,569 | 13,686 | 0, 0 |

So the board's DDR3 serves the tile core faster than the bench's model of a busy port, and the scan-out never ran
short. Stream lengths (17,832 and 1,872 words), palette format and the list builder's drop count (none) are as in
simulation.

What the owner saw besides:
- **480i flickered more on Samurai Shodown VI than on Metal Slug 6.** Samurai Shodown VI's select screen has
  one-line detail (thin outlines, small portraits, the title text); Metal Slug 6 draws line-doubled art, whose two
  fields are the same. The board blends neighbouring lines in 15 kHz mode, which this build did not do: the flicker
  filter is now in the scan-out (the menu option above).
- **Normal and Swapped fields looked the same**, as expected on these frames.
- **Only "Load frame (streamed)" worked.** "Load frame", Main_MiSTer's load straight into DDR3, did not. Main_MiSTer's
  current code does what the core expects: it signals the download with the file's size, writes the file through
  /dev/mem at `fpga_mem(0x30000000)` = 0x30000000, the address the core reads, and ends the download. The cause is
  not found yet.
- **After a streamed load, another file could not be chosen**: the OSD found no files and the MiSTer needed a reboot.
  A core that holds `ioctl_wait` up stops every transfer from Main_MiSTer, the OSD's too (`sys/sys_top.v`, the
  acknowledge waits on it), which would look like this. The bench now streams a second image while the player draws
  (`sim/aw2d/tb_sys.cpp -reload`): the core never holds the transfer up for more than 140 clocks, but the second
  picture came out as garbage. A list builder just out of reset was ready one clock before its start pulse reached
  it, and in that clock the stream FIFO still showed the previous image's last write pointer: the first word came from
  the old FIFO and the rest of the stream ran a word out of step. Fixed (`rtl/aw2d_sys.sv`); five reloads in all
  three modes are now exact. Whether this was the OSD problem too is for the next test.

Second test, 2026-11-23, with `atomiswave2d_20261123b.rbf`:
- **The flicker filter works:** Samurai Shodown VI at 480i no longer flickers annoyingly on the CRT; it looks like a
  normal 480i picture.
- **"Load frame" works**, one frame after another, and the OSD keeps finding the files.
- **"Load frame (streamed)" still breaks the file list:** after one streamed load the OSD usually finds no files until
  the MiSTer is rebooted (once a second load worked, but not after the next boot). Main_MiSTer's code does the same
  menu work after both kinds of load (`MENU_GENERIC_FILE_SELECTED`, the remembered path `Selected_F[]` per option,
  `game_docs_init`); every directory scan starts from a clear list. What differs: the streamed load sends the file
  in 4 KB pieces and calls `ProgressMessage` after each one, about 2,300 times for a 9 MB image, against about 36 for
  the direct load's 256 KB pieces, and each call runs the menu's state machine again; it also computes the file's
  CRC, which the direct load does only with cheats on. The core never holds the transfer up for long (bench, above).
  Not found; since the direct load works, and a game core will load its ROMs the same way, the streamed one is left
  as it is. Use "Load frame".

## Limits

- **No game runs:** the picture is still, there is no input and no sound.
- **One frame at a time:** loading another file replaces it.
- **The background** is the colour of the frame's background plane. Games that put a picture there show a plain colour.
- **Two ways to load:** "Load frame" uses Main_MiSTer's load-to-address. "Load frame (streamed)" sends the bytes
  through the core instead. Use "Load frame": after a streamed load the OSD usually finds no files until a reboot
  (above).
