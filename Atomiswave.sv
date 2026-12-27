//============================================================================
//
//  Atomiswave for MiSTer -- work in progress: the 2D core (a test build).
//
//  The whole machine (rtl/aw_sys.sv): the SH-4 (HS3-derived, rtl/sh4/) on its own clock, Holly's system block and DMA
//  engines, the cartridge board, the PowerVR2 as a lean 2D renderer, the AICA (its ARM and voices, no DSP yet), every
//  memory in DDR3. A game is loaded by its .mra (tools/aw_rom/mkmra.py) from your own MAME ROM zips straight into DDR3
//  at 0x24000000 (header, BIOS, cartridge). Video at 480i or 240p for a 15 kHz CRT.
//
//  This program is free software; you can redistribute it and/or modify it
//  under the terms of the GNU General Public License as published by the Free
//  Software Foundation; either version 3 of the License, or (at your option)
//  any later version.
//
//  This program is distributed in the hope that it will be useful, but WITHOUT
//  ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
//  FITNESS FOR A PARTICULAR PURPOSE.  See the GNU General Public License for
//  more details.
//
//============================================================================

// (the SDRAM module's pins are driven with main RAM there, AW_MAIN_SDRAM, or sound RAM, AW_SND_SDRAM: one of the two)
`ifdef AW_MAIN_SDRAM
`define AW_SDRAM_PINS
`endif
`ifdef AW_SND_SDRAM
`define AW_SDRAM_PINS
`endif
module emu
(
	`include "sys/emu_ports.vh"
);

///////// Default values for ports not used in this core /////////
assign ADC_BUS  = 'Z;
assign USER_OUT = '1;
assign {UART_RTS, UART_TXD, UART_DTR} = 0;
assign {SD_SCK, SD_MOSI, SD_CS} = 'Z;
`ifdef AW_SDRAM_PINS
// main RAM (rtl/sdram_main.sv) or sound RAM (rtl/aica_sdram.sv) in the SDRAM module, on the machine's clock: the chip's clock is that clock inverted, its
// byte masks follow A12:A11 (the MiSTer boards' convention)
wire [12:0] sd_a;
wire [1:0]  sd_ba;
wire [3:0]  sd_cmd;
wire [15:0] sd_dq_o;
wire        sd_dq_oe;
assign SDRAM_DQ = sd_dq_oe ? sd_dq_o : 16'hZZZZ;
assign SDRAM_A = sd_a;
assign SDRAM_BA = sd_ba;
assign {SDRAM_nCS, SDRAM_nRAS, SDRAM_nCAS, SDRAM_nWE} = sd_cmd;
assign SDRAM_CKE = 1'b1;
assign {SDRAM_DQMH, SDRAM_DQML} = sd_a[12:11];
altddio_out #(.extend_oe_disable("OFF"), .intended_device_family("Cyclone V"), .invert_output("OFF"), .lpm_hint("UNUSED"),
	.lpm_type("altddio_out"), .oe_reg("UNREGISTERED"), .power_up_high("OFF"), .width(1)) u_sdclk (
	.datain_h(1'b0), .datain_l(1'b1), .outclock(clk_sys), .dataout(SDRAM_CLK),
	.aclr(1'b0), .aset(1'b0), .oe(1'b1), .outclocken(1'b1), .sclr(1'b0), .sset(1'b0));
`else
assign {SDRAM_DQ, SDRAM_A, SDRAM_BA, SDRAM_CLK, SDRAM_CKE, SDRAM_DQML, SDRAM_DQMH, SDRAM_nWE, SDRAM_nCAS, SDRAM_nRAS, SDRAM_nCS} = 'Z;
`endif
assign VGA_SCALER  = 0;
assign VGA_DISABLE = 0;
assign HDMI_FREEZE = 0;
assign HDMI_BLACKOUT = 0;
assign AUDIO_S   = 1;
assign AUDIO_MIX = 0;
assign LED_DISK  = 0;
assign LED_POWER = 0;
assign BUTTONS   = 0;

//////////////////////////////////////////////////////////////////

wire [127:0] status;
wire   [1:0] buttons;
wire         forced_scandoubler;
wire         direct_video;
wire  [21:0] gamma_bus;
wire  [1:0] ar = status[122:121];
wire        p480;                           // Scan rate 31 kHz, switched to and kept: 480p (aw_scanrate.sv)
wire        sr_pend;                        // 31 kHz chosen, not switched to: the menu's warning and Switch lines
wire [127:0] sr_status;
wire        sr_set, sr_info_req;
wire  [7:0] sr_info;
reg   [2:0] scale_sel;
always @* case (status[34:32])
	3'd1:    scale_sel = 3'd1;
	3'd2:    scale_sel = 3'd4;
	3'd3:    scale_sel = 3'd2;
	3'd4:    scale_sel = 3'd3;
	default: scale_sel = 3'd0;
endcase
wire        fs_int = (ar == 2'd1) && (scale_sel != 3'd0) && (HDMI_WIDTH != 12'd0) && (HDMI_HEIGHT != 12'd0);

`include "build_id.v"
// No file line: the games come from .mra files only. Service menu (T12) holds the Test button (the board's test menu).
// The DV1 / CRT build (MISTER_DEBUG_NOHDMI: no HDMI scaler) leaves out what only the scaler uses: the HDMI deinterlace,
// Aspect ratio and Scale lines and video_freak. The HDMI build (AW_HDMI_ONLY, sys_top.v: HDMI only) keeps them.
// Scan rate (bit 1, 2026-12-25): 15 kHz, the Video line's 480i or 240p (bit 2 as before 2026-12-24, so saved settings
// keep their mode), or 31 kHz: 480p, the board's own VGA timing (aw2d_scanout.sv), shown on a second Video line,
// greyed. 31 kHz is used only after the warning lines and Switch (bit 21), and kept only if the OSD is opened within
// 15 s (the I line's countdown); a kept switch is bit 22 (aw_scanrate.sv). Bit 23 is the greyed line's (always 0).
// Bits 5, 7, 13 and 15 were older lines' (Diagnostics, Memory cache, Test clock, Elastic vblank): not reused.
// The HDMI build is always 480p into the scaler (the owner, 2026-12-27): no Scan rate, Video, 480i, HDMI deinterlace or
// I lines, Aspect ratio and Scale first. Every line keeps the DV1 build's bit, and its _HDMI MRAs the same set names, so
// both builds share each game's settings file (and button maps); the DV1 build's scan-rate bits (1-4, 6, 21-23) are not
// used by the HDMI build.
// The core's name (CONF_STR's first field, the owner, 2026-12-27) is the build's: AtomiswaveDV1 or AtomiswaveHDMI. The
// MiSTer names the settings file, button maps and gun calibration by the .mra's set name, not by this, so both builds
// still share them; MiSTer.ini sections go by either name, so [AtomiswaveHDMI] can have direct_video=0 while
// [MiSTer] or [AtomiswaveDV1] has 1 ([Atomiswave*] is both), and the OSD's help line shows it.
localparam CONF_STR = {
`ifdef AW_HDMI_ONLY
	"AtomiswaveHDMI;;",
`else
`ifdef MISTER_DEBUG_NOHDMI
	"AtomiswaveDV1;;",
`else
	"Atomiswave;;",
`endif
`endif
`ifdef AW_HDMI_ONLY
	"O[122:121],Aspect ratio,Original,Full Screen,[ARC1],[ARC2];",
	"O[34:32],Scale,Normal,V-Integer,HV-Integer,Narrower HV-Integer,HV-Integer+;",
`else
	"O[1],Scan rate,15 kHz,31 kHz;",
	"h6-,31 kHz is for VGA monitors;",
	"h6-,scalers (RT4K or OSSC) and;",
	"h6-,31 kHz arcade monitors. A;",
	"h6-,15 kHz-only CRT shows no;",
	"h6-,picture: some older ones;",
	"h6-,can even be damaged.;",
	"h6-,After the switch press the;",
	"h6-,OSD button within 15 s to;",
	"h6-,keep 31 kHz. Otherwise it;",
	"h6-,returns to 15 kHz by itself.;",
	"h6R[21],Switch to 31 kHz;",
	"H5O[2],Video,480i,240p;",
	"h5D5O[23],Video,480p;",
	"D1O[3],480i fields,Normal,Swapped;",
	"D1O[6],480i flicker filter,On,Off;",
`endif
	"O[14],Flip screen,Off,On;",
	"O[20:19],Elastic vblank,Auto,On,Off;",
`ifndef MISTER_DEBUG_NOHDMI
`ifndef AW_HDMI_ONLY
	"O[4],HDMI deinterlace,Weave,Bob;",
`endif
`endif
	"P1,CPU clock (overclock);",
	"P1O[9:8],Clock,73.6 MHz: No OC (Safe),90 MHz: Min OC,101 MHz: Avg OC,115.7 MHz: Max OC;",
	"P1R0,Reset to apply;",
	"P1-;",
	"P1-,Above 73.6 MHz the CPU runs;",
	"P1-,faster than the FPGA design;",
	"P1-,is verified for. Games may;",
	"P1-,then hang or restart or show;",
	"P1-,glitches: if one does lower;",
	"P1-,the clock for that game.;",
	"P1-,Overclocking is generally;",
	"P1-,safe to try: only the clock;",
	"P1-,is raised (no voltage) so it;",
	"P1-,should not harm the MiSTer.;",
	"P1-,Use it at your own risk.;",
	"-;",
	"O[10],Autosave NVRAM,On,Off;",
	"T[11],Save NVRAM;",
	"T[12],Service menu;",
	"-;",
	"H2O[46:45],Crosshair,Off,P1,P2,P1+P2;",
	"H3O[48:47],P1 stick,Auto,Aim,D-pad;",
	"H3O[50:49],P2 stick,Auto,Aim,D-pad;",
	"H4O[52:51],Mouse aims,P1,P2,Off;",
	"H4-;",
`ifndef MISTER_DEBUG_NOHDMI
`ifndef AW_HDMI_ONLY
	"O[122:121],Aspect ratio,Original,Full Screen,[ARC1],[ARC2];",
	"O[34:32],Scale,Normal,V-Integer,HV-Integer,Narrower HV-Integer,HV-Integer+;",
	"-;",
`endif
`endif
	"R0,Reset;",
	"J1,A,B,C,D,E,Start,Coin,Test,Service;",
	"jn,A,B,X,Y,R,Start,Select,L,R2;",
`ifndef AW_HDMI_ONLY
	"I,Keep 31 kHz? Press OSD: 1,Keep 31 kHz? Press OSD: 2,Keep 31 kHz? Press OSD: 3,Keep 31 kHz? Press OSD: 4,",
	"Keep 31 kHz? Press OSD: 5,Keep 31 kHz? Press OSD: 6,Keep 31 kHz? Press OSD: 7,Keep 31 kHz? Press OSD: 8,",
	"Keep 31 kHz? Press OSD: 9,Keep 31 kHz? Press OSD: 10,Keep 31 kHz? Press OSD: 11,Keep 31 kHz? Press OSD: 12,",
	"Keep 31 kHz? Press OSD: 13,Keep 31 kHz? Press OSD: 14,Keep 31 kHz? Press OSD: 15,Back to 15 kHz;",
`endif
	"V,v",`BUILD_DATE
};

////////////////////   CLOCKS   ///////////////////

wire clk_sys;           // 81 MHz: the machine (pixels 81 / 6 = 13.5 MHz)
wire clk_cpu;           // the SH-4: 73.6, 90, 101.25 or 115.7 MHz by the OSD (cpu_clk.sv), set while the machine is held
wire pll_locked;

pll pll
(
	.refclk(CLK_50M),
	.rst(0),
	.outclk_0(clk_sys),
	.locked(pll_locked)
);

wire       cpu_clk_busy;
wire [7:0] cpu_pclk;    // the timers' tick: cpu_pclk / 81 of the CPU's clocks
reg        hold = 1'b1;
cpu_clk u_cpuclk (.clk_50(CLK_50M), .sel(status[9:8]), .hold(hold), .clk_cpu(clk_cpu), .busy(cpu_clk_busy),
	.pclk_num(cpu_pclk));

///////////////////////////////////////////////////

wire         ioctl_download;
wire         ioctl_wr;
wire  [15:0] ioctl_index;
wire  [26:0] ioctl_addr;
wire   [7:0] ioctl_dout;
wire  [31:0] joystick_0, joystick_1, joystick_2, joystick_3;
wire  [15:0] joystick_l_analog_0, joystick_l_analog_1;
wire  [24:0] ps2_mouse;
wire   [7:0] hdr_flags;         // the game's header (tools/aw_rom/mkmra.py): bit 0 a light-gun game
wire         gun_game;          // a light-gun game is loaded: its OSD lines, its inputs (below)
wire         pdl_game, whl_game; // a paddle game, a driving game: their controllers' analogue axes (below)
wire         trk_game;          // a trackball game (Sega Bass Fishing Challenge): its mice's motion (aw_track.sv)
wire         tch_game;          // a touch-panel game (Victory Furlong): player 1's aim is the touch (aw_touch.sv)
wire         no_elastic;        // a game that runs slower with the elastic vblank (the header's bit 4, mkmra.py)

wire         ioctl_upload;
wire   [7:0] nv_rdata;
wire         nv_stall;
reg          nv_req = 1'b0;
localparam [7:0] NV_INDEX = 8'd4;     // the backup SRAM: the MRA's <nvram index="4" size="131072"/>
// (the menu text from a block RAM, the framework's own option: its byte a clock after the count, which the HPS's
// strobes are far apart for; 2026-12-19, room: was a mux over the whole string)
hps_io #(.CONF_STR(CONF_STR), .CONF_STR_BRAM(1)) hps_io
(
	.clk_sys(clk_sys),
	.HPS_BUS(HPS_BUS),
	.EXT_BUS(),

	.buttons(buttons),
	.status(status),
	.status_menumask({9'd0, sr_pend, p480, ~(gun_game | pdl_game | trk_game | tch_game), ~(gun_game | pdl_game | tch_game), ~gun_game, status[2] | p480, direct_video}),
	// 1: 240p or 480p, the 480i lines greyed out; 2: not a gun game, the crosshair's line hidden; 3: neither a gun nor
	// a paddle game, the aim's lines hidden; 5: 480p, the Video line's 480i/240p hidden and its greyed 480p shown;
	// 6: 31 kHz chosen, not switched to, the warning and Switch lines shown
	.status_in(sr_status),
	.status_set(sr_set),
	.info_req(sr_info_req),
	.info(sr_info),
	.forced_scandoubler(forced_scandoubler),
	.direct_video(direct_video),
	.gamma_bus(gamma_bus),

	.joystick_0(joystick_0),
	.joystick_1(joystick_1),
	.joystick_2(joystick_2),
	.joystick_3(joystick_3),
	.joystick_l_analog_0(joystick_l_analog_0),
	.joystick_l_analog_1(joystick_l_analog_1),
	.ps2_mouse(ps2_mouse),

	.ioctl_download(ioctl_download),
	.ioctl_index(ioctl_index),
	.ioctl_wr(ioctl_wr),
	.ioctl_addr(ioctl_addr),
	.ioctl_dout(ioctl_dout),
	.ioctl_upload(ioctl_upload),
	.ioctl_upload_req(nv_req),
	.ioctl_upload_index(NV_INDEX),
	.ioctl_din(nv_rdata),
	.ioctl_rd(),
	.ioctl_wait(nv_stall)
);

`ifdef AW_HDMI_ONLY
// the HDMI build: always 480p (no scan rate switch; the DV1 build's scan-rate bits in the shared settings file unused)
assign p480        = 1'b1;
assign sr_pend     = 1'b0;
assign sr_status   = 128'd0;
assign sr_set      = 1'b0;
assign sr_info_req = 1'b0;
assign sr_info     = 8'd0;
wire   v_p240      = 1'b0;
wire   v_swap      = 1'b0;
wire   v_filt      = 1'b0;
`else
aw_scanrate #(.TRIG((128'd1 << 0) | (128'd1 << 11) | (128'd1 << 12)), .SEC(27'd81_000_000)) u_scanrate
(
	.clk(clk_sys), .status(status), .osd(OSD_STATUS), .out31(p480), .pend(sr_pend),
	.status_in(sr_status), .status_set(sr_set), .info_req(sr_info_req), .info(sr_info)
);
wire   v_p240      = status[2] & ~p480;
wire   v_swap      = status[3];
wire   v_filt      = ~status[6];
`endif

///////////////////////   LOAD   ///////////////////////

// The game goes straight into DDR3 at 0x24000000 from the MAME zips by an .mra (tools/aw_rom/mkmra.py): the BIOS and
// the cartridge's pieces as index 2, each written by Main_MiSTer at its own address, the saved backup SRAM as index 4
// (through the core: aw_nvram.sv), then the header as index 1, last. The machine is held from the first download on and
// starts when an index-1 download ends, then reads the header itself. (A single .aw image file through the OSD was the
// other way in, taken out 2026-11-29.)
wire        game_dl = ioctl_download && (ioctl_index[5:0] == 6'd1);
wire        part_dl = ioctl_download && (ioctl_index[5:0] == 6'd2);
reg         game_dl_d = 1'b0;
reg         loaded = 1'b0;
always @(posedge clk_sys)
begin
	game_dl_d <= game_dl;
	if (part_dl || (game_dl && !game_dl_d)) loaded <= 1'b0;
	if (game_dl_d && !game_dl) loaded <= 1'b1;
end
assign gun_game = loaded && hdr_flags[0];
assign pdl_game = loaded && hdr_flags[2:1] == 2'd1;
assign whl_game = loaded && hdr_flags[2:1] == 2'd2;
assign trk_game = loaded && hdr_flags[2:1] == 2'd3;
assign tch_game = loaded && hdr_flags[6];
assign no_elastic = loaded && hdr_flags[4];
// the OSD's Elastic vblank (status 20:19, 2026-12-17, asked for by a player; the line after Flip screen since
// 2026-12-19, the owner's order): Auto as the game's header says (off in Metal Slug 6, Dirty Pigskin Football, NeoGeo
// Battle Coliseum and Extreme Hunting), On, Off; in the gun games too since 2026-12-19 (off there before, as a
// precaution never measured: Ranger Mission and Extreme Hunting 2 drew every second vblank with the CPU just over a
// field; Extreme Hunting's gun does not work with it, the owner's test of build 20261219a: its header has bit 4)
wire         elastic = (status[20:19] == 2'd0) ? ~no_elastic : (status[20:19] == 2'd1);

// The backup SRAM to and from the SD card (as the owner's PGM2 and Atari GX2 cores): a game's load clears it first (the
// last game's must not stay), Main_MiSTer then sends the saved file if there is one (index 4); the core asks it to
// read the SRAM back (ioctl_upload_req) when the OSD opens after the game wrote it (Autosave NVRAM On, the default) and
// on Save NVRAM. The games write it often (the BIOS some 45 times a field), so with Autosave a save comes with every
// opening of the OSD while a game runs.
wire        nv_dl = ioctl_download && (ioctl_index[7:0] == NV_INDEX);
wire        nv_ul = ioctl_upload && (ioctl_index[7:0] == NV_INDEX);
wire        sram_wr;
reg         part_dl_d = 1'b0, nv_cleared = 1'b0, nv_clr = 1'b0;
reg         nv_dirty = 1'b0, nv_ul_d = 1'b0, osd_d = 1'b0, save_d = 1'b0;
always @(posedge clk_sys)
begin
	part_dl_d <= part_dl;
	nv_clr <= part_dl && !part_dl_d && !nv_cleared;
	if (nv_clr) nv_cleared <= 1'b1;
	if (game_dl_d && !game_dl) nv_cleared <= 1'b0;
	nv_ul_d <= nv_ul;
	osd_d   <= OSD_STATUS;
	save_d  <= status[11];
	nv_req  <= (nv_dirty & !status[10] & OSD_STATUS & !osd_d) | (status[11] & !save_d);
	if (sram_wr) nv_dirty <= 1'b1;
	else if (game_dl || part_dl || nv_dl || (nv_ul && !nv_ul_d)) nv_dirty <= 1'b0;
end

wire        reset_sw = RESET | status[0] | buttons[1];
// the machine is held at least 4,096 clocks after its last reason (time for cpu_clk.sv to see it) and while the CPU's
// clock is being set; a new clock is set only then, so it never changes under a running CPU
(* altera_attribute = "-name SYNCHRONIZER_IDENTIFICATION FORCED_IF_ASYNCHRONOUS" *) reg [1:0] ccb_s;
reg  [11:0] hold_n;
wire        hold_why = reset_sw | game_dl | part_dl | nv_dl | !loaded | !pll_locked;
always @(posedge clk_sys)
begin
	ccb_s <= {ccb_s[0], cpu_clk_busy};
	hold_n <= hold_why ? 12'hFFF : (hold_n != 12'd0) ? hold_n - 12'd1 : 12'd0;
	hold <= hold_why | (hold_n != 12'd0) | ccb_s[1];
end
// The DDR3 side (the arbiter, the scan-out, aw_nvram.sv) is held with the MiSTer's own reset, RESET, and 1,024 clocks
// after it (2026-12-20, from another build of this core). Main_MiSTer keeps the FPGA's DDR3 ports in reset while it
// loads a core and opens them after the configuration, with RESET up until then. Released by the PLL's lock alone, the
// scan-out's first read could go out before the ports were open: lost, with the arbiter waiting for its data for ever
// and every write behind it (no header read, a game that never starts; a second load runs). hold outlasts it (4,096).
(* altera_attribute = "-name SYNCHRONIZER_IDENTIFICATION FORCED_IF_ASYNCHRONOUS" *) reg [1:0] rst_sys_s = 2'b11;
reg  [9:0] rst_mem_n = 10'h3FF;
reg        rst_mem = 1'b1;
always @(posedge clk_sys)
begin
	rst_sys_s <= {rst_sys_s[0], RESET};
	rst_mem_n <= (rst_sys_s[1] | ~pll_locked) ? 10'h3FF : (rst_mem_n != 10'd0) ? rst_mem_n - 10'd1 : 10'd0;
	rst_mem <= rst_sys_s[1] | ~pll_locked | (rst_mem_n != 10'd0);
end

///////////////////////   INPUT   ///////////////////////

// MiSTer joystick bits: 0 right, 1 left, 2 down, 3 up, then J1's buttons: 4 A, 5 B, 6 C, 7 D, 8 E, 9 Start, 10 Coin,
// 11 Test, 12 Service. The Atomiswave controller's key bits (holly_maple.sv): 0 BTN2, 1 BTN1, 2 BTN0, 3 START, 4 UP,
// 5 DOWN, 6 LEFT, 7 RIGHT, 9 BTN4, 10 BTN3, 13 SERVICE, 14 TEST.
function automatic [15:0] awpad(input [31:0] j);
	awpad = {1'b0, j[11], j[12], 2'b00, j[7], j[8], 1'b0, j[0], j[1], j[2], j[3], j[9], j[4], j[5], j[6]};
endfunction
wire [15:0] pad [0:3];
// the OSD's Service menu: Test held a quarter of a second, as if pressed on the board (its test menu)
reg  [24:0] svc_n = 25'd0;
reg         svc_d = 1'b0;
always @(posedge clk_sys)
begin
	svc_d <= status[12];
	if (status[12] && !svc_d) svc_n <= 25'd20_000_000;
	else if (svc_n != 25'd0) svc_n <= svc_n - 25'd1;
end
// A light-gun game (aw_guns.sv): button 1 is the gun's trigger, on the gun's own bus; button 2 (and the mouse's right)
// the pump, the controller's BTN0, as Flycast's awavelg_button_mapping
wire [18:0] gun_aim [0:1];
wire  [1:0] gun_trig, gun_pump;
function automatic [15:0] gunpad(input [15:0] p, input pump);
	gunpad = {p[15:3], pump, 2'b00};
endfunction
// A driving game: buttons 2 and 3 are its pedals (pad_axis, below) and nothing else, as Flycast's ftspeed_inputs and
// maxspeed_inputs (the owner's report, 2026-12-16: Faster Than Speed's gas and brake pressed its BTN1 and BTN2 too)
function automatic [15:0] whlpad(input [15:0] p);
	whlpad = {p[15:2], 2'b00};
endfunction
// A trackball game: the mouse's left and right buttons are buttons 1 and 2 of the player it moves (Rotate Left / Right
// in Sega Bass Fishing Challenge), so a mouse alone plays
// Its cabinet has a trackball and four buttons and no stick: the d-pad and the sticks roll the trackball (aw_track.sv)
// and are not the controller's directions; buttons 3 and 4 are its left and right point (Change spot). The game takes
// any controller input in its menus as the choice made (Flycast: UP, DOWN, LEFT, RIGHT, BTN0, BTN1 all chose the first
// option), and moves their cursor by the trackball only (the owner's report, 2026-12-23: the stick chose at once).
function automatic [15:0] trkpad(input [15:0] p);
	trkpad = {p[15:11], 1'b0, p[9:8], p[10], p[0], 2'b00, p[3:1], 1'b0};
endfunction
wire  [1:0] trk_btn [0:1];
assign trk_btn[0] = (trk_game && status[52:51] == 2'd0) ? ps2_mouse[1:0] : 2'b00;
assign trk_btn[1] = (trk_game && status[52:51] == 2'd1) ? ps2_mouse[1:0] : 2'b00;
// A touch-panel game: button 1 is the touch (aw_touch.sv), and nothing on the controller
assign pad[0] = (gun_game ? gunpad(awpad(joystick_0), gun_pump[0]) : whl_game ? whlpad(awpad(joystick_0))
                : tch_game ? (awpad(joystick_0) & ~16'h0004) : trk_game ? trkpad(awpad(joystick_0)) : awpad(joystick_0))
              | {13'd0, trk_btn[0][0], trk_btn[0][1], 1'b0} | ((svc_n != 25'd0) ? 16'h4000 : 16'h0000);
assign pad[1] = (gun_game ? gunpad(awpad(joystick_1), gun_pump[1]) : whl_game ? whlpad(awpad(joystick_1))
                : trk_game ? trkpad(awpad(joystick_1)) : awpad(joystick_1))
              | {13'd0, trk_btn[1][0], trk_btn[1][1], 1'b0};
assign pad[2] = awpad(joystick_2);
assign pad[3] = awpad(joystick_3);
wire  [3:0] coin = {joystick_3[10], joystick_2[10], joystick_1[10], joystick_0[10]};
// The analogue games' axes 2 to 5 (holly_maple.sv), as Flycast's per-game input tables:
//   Block Pong-Pong: X inverted, Y, X, Y of the player's paddle: the position aw_guns.sv holds, moved by the stick
//     (its position), the d-pad (four steps a field) or the mouse
//   the driving games: the wheel, the accelerator, the brake, 0x80. The wheel is the stick's X, or all the way while
//     the d-pad is held; the pedals are buttons 2 and 3, all the way down
//   Sega Bass Fishing Challenge: its trackballs' motion, {Y, X} (aw_track.sv: the mouse and the left stick)
wire [15:0] pdl_pos [0:1];
function automatic [7:0] ainv(input [7:0] v);
	ainv = (v == 8'd0) ? 8'hFF : 8'd0 - v;
endfunction
function automatic [31:0] whl_axis(input [31:0] j, input [15:0] a);
	logic [7:0] m, st;
	begin
		m = a[7] ? 8'd0 - a[7:0] : a[7:0];
		st = j[1] ? 8'h00 : j[0] ? 8'hFF : (m >= 8'd8) ? a[7:0] ^ 8'h80 : 8'h80;
		whl_axis = {8'h80, {8{j[6]}}, {8{j[5]}}, st};
	end
endfunction
wire [31:0] pad_axis [0:1];
wire [31:0] trk_xy [0:1];
wire  [1:0] trk_take;
assign pad_axis[0] = trk_game ? trk_xy[0] : whl_game ? whl_axis(joystick_0, joystick_l_analog_0)
                              : {pdl_pos[0][15:8], pdl_pos[0][7:0], pdl_pos[0][15:8], ainv(pdl_pos[0][7:0])};
assign pad_axis[1] = trk_game ? trk_xy[1] : whl_game ? whl_axis(joystick_1, joystick_l_analog_1)
                              : {pdl_pos[1][15:8], pdl_pos[1][7:0], pdl_pos[1][15:8], ainv(pdl_pos[1][7:0])};

///////////////////////   THE MACHINE   ///////////////////////

wire        ce_pix, hblank, vblank, hsync, vsync, field;
wire [23:0] rgb;
wire [255:0] dbg;
wire [191:0] dbg2;
wire [31:0] dbg3;
wire        hdr_ok;
wire signed [15:0] audio_l, audio_r;
// the timers' 50 MHz against the CPU's clock: 5 x divider / 81 of it (cpu_clk.sv)
// the end-of-list interrupts from the list builder, as before 2026-12-10: status bit 13 in a debug build (no OSD line);
// DDR3 writes that do not wait for the reads in flight (aw_sys.sv's ddr_wovr): status bits 17:16 in a debug build, on
// in the others since build 20261210m (off before). At 101 MHz it holds (debug build 20261210a_dbg, four games' attract loops 16 times each way, no stop;
// over the same game content Demolish Fist +3.5%, the other three nothing measurable), and it is not what stops
// build 20261210d at 115.7 MHz (all four seeds): the switch build 20261210e_sw, one placement with it on status bits,
// stops The Rumble Fish and Demolish Fist with it off as with it on (board6/sw1.log). The builds
// qualified on the board since 20261211a have it on.
// Bit 2 (status 18 in a debug build): the CH2 DMA's reads ahead of the renderer's (aw2d_ddrarb.sv's rdhi); off: the
// board gave 1.000 to 1.001 for it (20261210f_dbg, Demolish Fist and Dolphin Blue at 101 MHz)
`ifdef AW_DBGTAW
`define AW_TA_LATE status[13]
`define AW_DDR_WOVR status[18:16]
`else
`define AW_TA_LATE 1'b0
`define AW_DDR_WOVR 3'b011
`endif
aw_sys #(.PCLK_NUM(55), .PCLK_DEN(81), .PCLK_RT(1), .CLK_HZ(81_000_000)) u_sys
(
	.clk_cpu(clk_cpu), .clk(clk_sys), .rst_mem(rst_mem), .rst(hold), .hdr_ok(hdr_ok), .pclk_num(cpu_pclk),
	.pad(pad), .pad_present(4'b0011), .coin(coin), .gun_aim(gun_aim), .gun_trig(gun_trig), .pad_axis(pad_axis), .trk_take(trk_take), .tch_pos(pdl_pos[0]), .tch_on(gun_trig[0]), .hdr_flags(hdr_flags),
	.p240(v_p240), .p480(p480), .swap(v_swap), .filt(v_filt), .flip(status[14]), .elastic(elastic), .ta_late(`AW_TA_LATE), .ddr_wovr(`AW_DDR_WOVR), .spg_fast(1'b0), .l2_dis(1'b0),
	.ce_pix, .hblank, .vblank, .hsync, .vsync, .field, .rgb,
	.audio_l, .audio_r,
	.ld_we(1'b0), .ld_addr(26'd0), .ld_data(64'd0), .ld_be(8'd0), .ld_busy(),
	.nv_clr, .nv_dl, .nv_wr(ioctl_wr), .nv_ul, .nv_addr(ioctl_addr[16:0]), .nv_wdata(ioctl_dout), .nv_rdata, .nv_stall,
	.sram_wr,
	.ddr_busy(DDRAM_BUSY), .ddr_burst(DDRAM_BURSTCNT), .ddr_addr(DDRAM_ADDR), .ddr_dout(DDRAM_DOUT),
	.ddr_dout_ready(DDRAM_DOUT_READY), .ddr_rd(DDRAM_RD), .ddr_din(DDRAM_DIN), .ddr_be(DDRAM_BE), .ddr_we(DDRAM_WE),
`ifdef AW_SDRAM_PINS
	.sd_a, .sd_ba, .sd_cmd, .sd_dq_o, .sd_dq_oe, .sd_dq_i(SDRAM_DQ),
`endif
	.dbg, .dbg2, .dbg3, .dbg_reg(), .dbg_reg_we(), .dbg_reg_addr(), .dbg_reg_wdata(), .dbg_ta()
);
assign DDRAM_CLK = clk_sys;

assign AUDIO_L = audio_l;
assign AUDIO_R = audio_r;

///////////////////////   VIDEO   ///////////////////////

// (status bits 5 and 7 were the diagnostic overlay and the second-level cache's switch, taken out 2026-11-29 for the
// room they took: the debug builds' register log, AW_DBGLOG, shows what the overlay did)
// the guns' crosshairs (OSD) over the picture; in the touch-panel game player 1's, always (the pointer)
wire [23:0] gun_rgb;
aw_guns u_guns
(
	.clk(clk_sys), .rst(hold | ~(gun_game | pdl_game | tch_game)), .fast(pdl_game), .pos0(pdl_pos[0]), .pos1(pdl_pos[1]),
	.joy0(joystick_0), .joy1(joystick_1), .ana0(joystick_l_analog_0), .ana1(joystick_l_analog_1), .mouse(ps2_mouse),
	.mode0(status[48:47]), .mode1(status[50:49]), .ms_who(status[52:51]), .flip(status[14]),
	.aim0(gun_aim[0]), .aim1(gun_aim[1]), .trig(gun_trig), .pump(gun_pump),
	.show(gun_game ? status[46:45] : tch_game ? 2'b01 : 2'b00), .p480(p480), .ce(ce_pix), .hblank(hblank), .vblank(vblank), .rgb_in(rgb),
	.rgb_out(gun_rgb)
);
wire [23:0] ovl_rgb = hold ? 24'd0 : gun_rgb;
// a trackball game's two trackballs
aw_track u_track
(
	.clk(clk_sys), .rst(hold | ~trk_game), .ana0(joystick_l_analog_0), .ana1(joystick_l_analog_1),
	.dp0(joystick_0[3:0]), .dp1(joystick_1[3:0]), .mouse(ps2_mouse),
	.ms_who(status[52:51]), .vblank(vblank), .take(trk_take), .xy0(trk_xy[0]), .xy1(trk_xy[1])
);

wire        vga_de_mix;
assign CLK_VIDEO = clk_sys;
assign VGA_F1 = field;
assign VGA_SL = 2'd0;
`ifdef AW_HDMI_ONLY
assign HDMI_BOB_DEINT = 1'b0;           // 480p only: nothing to deinterlace (the scaler's INTER is off, sys_top.v)
`else
assign HDMI_BOB_DEINT = status[4];
`endif
video_mixer #(.LINE_LENGTH(640), .HALF_DEPTH(0), .GAMMA(1)) video_mixer
(
	.CLK_VIDEO(clk_sys),
	.CE_PIXEL(CE_PIXEL),
	.ce_pix(ce_pix),
	.scandoubler(1'b0),         // none in either build: the DV1 build has 480p, the HDMI build has no analogue output
	.hq2x(1'b0),
	.gamma_bus(gamma_bus),
	.R(ovl_rgb[23:16]),
	.G(ovl_rgb[15:8]),
	.B(ovl_rgb[7:0]),
	.HSync(hsync),
	.VSync(vsync),
	.HBlank(hblank),
	.VBlank(vblank),
	.HDMI_FREEZE(1'b0),
	.freeze_sync(),
	.VGA_R(VGA_R),
	.VGA_G(VGA_G),
	.VGA_B(VGA_B),
	.VGA_VS(VGA_VS),
	.VGA_HS(VGA_HS),
	.VGA_DE(vga_de_mix)
);

`ifdef MISTER_DEBUG_NOHDMI
assign VGA_DE    = vga_de_mix;
assign VIDEO_ARX = 13'd4;
assign VIDEO_ARY = 13'd3;
`else
video_freak video_freak
(
	.CLK_VIDEO(CLK_VIDEO),
	.CE_PIXEL(CE_PIXEL),
	.VGA_VS(VGA_VS),
	.HDMI_WIDTH(HDMI_WIDTH),
	.HDMI_HEIGHT(HDMI_HEIGHT),
	.VGA_DE(VGA_DE),
	.VIDEO_ARX(VIDEO_ARX),
	.VIDEO_ARY(VIDEO_ARY),
	.VGA_DE_IN(vga_de_mix),
	.ARX(fs_int ? HDMI_WIDTH  : (ar == 2'd0) ? 12'd4 : {10'd0, ar - 2'd1}),
	.ARY(fs_int ? HDMI_HEIGHT : (ar == 2'd0) ? 12'd3 : 12'd0),
	.CROP_SIZE(12'd0),
	.CROP_OFF(5'd0),
	.SCALE(scale_sel)
);
`endif

///////////////////////   LED   ///////////////////////

// on while loading or held, then blinking with the fields the renderer draws
assign LED_USER = hold ? 1'b1 : dbg[124];

endmodule
