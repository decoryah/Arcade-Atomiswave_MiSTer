// aica_dsp.sv: the AICA's effect DSP (reverb, echo, chorus). 128 steps of 4 clocks a sample, started when the voices'
// pass ends (go); a step's sound RAM read or write waits for the DDR3 port (the steps stop meanwhile), so a sample
// takes 512 clocks and a little more for each memory step, well within the 1,836 of a sample at 81 MHz.
//
// The datapath and every rule are those of caique's aica_dsp.sv (rtl/v1), its sample model's dsp_step
// (model/sample-model/aica_model.cpp) and its float format (model/src/dsp_float.h), which are checked against the chip:
// https://github.com/skmp (caique-rtl), Copyright 2026 Stefanos Kornilios Mitsis Poiitidis, MIT licence:
//   Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
//   documentation files (the "Software"), to deal in the Software without restriction, including without limitation
//   the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and
//   to permit persons to whom the Software is furnished to do so, subject to the following conditions: The above
//   copyright notice and this permission notice shall be included in all copies or substantial portions of the
//   Software. THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT
//   LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT
//   SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION
//   OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
//   DEALINGS IN THE SOFTWARE.
// Left out: the chip's 512-clock frame and its bus slots (the fixed pair, a playing channel's slot dropping the
// DSP's access, other masters' reads landing in the shared read latch), as Flycast leaves them out; TESTB0 (0x2804
// bit 15). EXTS (the CD inputs) read 0.
//
// Step s, clocks t0..t3 (counted only while the DSP runs and is not waiting):
//   t0  MPRO[s], COEF[s] read; an odd step takes the read latch's copy (memval) for IWT
//   t1  decode; TEMP[TRA + MDEC_CT], MEMS[IRA], MADRS[MASA] read; SHIFTED of the previous step's ACC
//   t2  X * Y + B into ACC, Y_REG; the step's MWT (or MRD without an MWT) goes to sound RAM: the DSP waits for it
//   t3  TEMP / MEMS / FRC / ADRS / EFREG writes; an odd step copies the read latch
// The CPUs reach the buffers (0x3000-0x45BF) only while the DSP is idle (cpu_en: aica_top holds their accesses
// until then), so a buffer's read port is the DSP's whenever it runs, waiting included.
`default_nettype none
module aica_dsp (
	input  logic        clk,
	input  logic        rst,
	input  logic        go,             // a sample: run the 128 steps (one that comes while running starts when it ends)
	output logic        busy,
	input  logic [15:0] rbpl,           // 0x2804: RBP [11:0] (8 KB units), RBL [14:13]
	// the CPUs' buffer accesses (cpu_en: the DSP is idle); reads answer the next clock
	input  logic        cpu_en,
	input  logic        cpu_we,
	input  logic [14:0] cpu_off,        // register byte offset 0x3000-0x45BF
	input  logic [15:0] cpu_wdata,
	output logic [15:0] cpu_rdata,
	// MIXS: the voices' 16 sends of the sample (20 bits)
	output logic [3:0]  mixs_sel,
	input  logic [19:0] mixs_val,
	// sound RAM (16-bit words): a request held until ram_ack (a read's data with it)
	output logic        ram_req,
	output logic        ram_we,
	output logic [19:0] ram_addr,
	output logic [15:0] ram_wdata,
	input  logic        ram_ack,
	input  logic [15:0] ram_rdata,
	// the 16 outputs (EFREG) for the mixer: ef_rd is output ef_ra, a clock later
	input  logic [3:0]  ef_ra,
	output logic signed [15:0] ef_rd
);
	function automatic logic [15:0] dsp_pack(input logic [23:0] val);
		logic [23:0] tt; int e; logic [23:0] v;
		tt = val ^ {val[22:0], 1'b0};
		e = 0;
		for (int k = 0; k < 12; k++) if (e == k && !tt[23 - k]) e = k + 1;
		v = (e < 12) ? ((val << e) & 24'h3FFFFF) : (val << 11);
		return {val[23], 4'(e), v[21:11]};
	endfunction
	function automatic logic [23:0] dsp_unpack(input logic [15:0] f);
		logic [23:0] v; int e;
		e = int'(f[14:11]);
		v = {f[15], 1'b0, f[10:0], 11'd0};
		if (e > 11) begin e = 11; v[22] = f[15]; end
		else v[22] = ~f[15];
		return 24'($signed(v) >>> e);
	endfunction

	// ---- sequencing ----
	logic        run, wt, pend;         // running; waiting for sound RAM; a sample to run next
	logic [6:0]  step;
	logic [1:0]  t;
	logic [15:0] mdec;                  // MDEC_CT: down by one after each sample
	wire         ce = run && !wt;
	assign busy = run;

	// ---- buffers (simple dual-port: one read port, one write port; data the clock after the address) ----
	logic [6:0]  ip_ra; logic [63:0] mpro_q;
	logic [6:0]  cf_ra; logic [12:0] coef_q;
	logic [5:0]  ma_ra; logic [15:0] ma_q;
	logic [6:0]  tp_ra, tp_wa; logic [23:0] tp_q, tp_wd; logic tp_we; logic [1:0] tp_lane;
	logic [4:0]  ms_ra, ms_wa; logic [23:0] ms_q, ms_wd; logic ms_we; logic [1:0] ms_lane;
	logic        mpro_we, coef_we, madrs_we;
	logic [12:0] coef_m [0:127];
	logic [15:0] madrs_m [0:63];
	wire  [6:0]  mpro_row = cpu_off[10:4] ^ 7'h40;          // (offset - 0x3400) >> 4
	// MPRO cleared after a reset, a row a clock, the DSP not started meanwhile (2026-12-23): its block RAMs kept the
	// program through MiSTer's reset while RBP went back to 0, so the old program's ring buffer writes landed on the
	// sound driver at the start of sound RAM as the game loaded it again (The King of Fighters XI stayed black after
	// the Sammy logo, its driver's timer count never moving). A load starts with it all zero; a reset now does too.
	logic [7:0]  mp_clr;                // the row being cleared (128: done)
	wire         mp_cl = !mp_clr[7];
	wire  [6:0]  mp_wa = mp_cl ? mp_clr[6:0] : mpro_row;
	wire  [15:0] mp_wd = mp_cl ? 16'd0 : cpu_wdata;
	// MPRO's four words a row in two blocks of two (byte enables: a word's two bytes), TEMP's and MEMS's two lanes in a
	// block each (the low byte, the high two): 2026-12-25, room (were a block each of the eight)
	logic [7:0]  mp_be;
	always_comb for (int k = 0; k < 4; k++) mp_be[2 * k +: 2] = {2{mp_cl || cpu_off[3:2] == 2'(k)}};
	bram_be #(.W(64), .D(128), .LANE(32)) u_mpro (.clk, .we(mp_cl || mpro_we), .wa(mp_wa), .be(mp_be), .wd({4{mp_wd}}),
		.ra(ip_ra), .rq(mpro_q));
	logic [31:0] tp_q32, ms_q32;
	bram_be #(.W(32), .D(128), .LANE(32)) u_temp (.clk, .we(tp_we), .wa(tp_wa), .be({1'b0, {2{tp_lane[1]}}, tp_lane[0]}),
		.wd({8'd0, tp_wd}), .ra(tp_ra), .rq(tp_q32));
	bram_be #(.W(32), .D(32), .LANE(32)) u_mems (.clk, .we(ms_we), .wa(ms_wa), .be({1'b0, {2{ms_lane[1]}}, ms_lane[0]}),
		.wd({8'd0, ms_wd}), .ra(ms_ra), .rq(ms_q32));
	assign tp_q = tp_q32[23:0];
	assign ms_q = ms_q32[23:0];
	always_ff @(posedge clk) begin
		if (mp_cl) mp_clr <= mp_clr + 8'd1;
		if (rst) mp_clr <= 8'd0;
		coef_q <= coef_m[cf_ra];
		if (coef_we) coef_m[cpu_off[8:2]] <= cpu_wdata[15:3];
		ma_q <= madrs_m[ma_ra];
		if (madrs_we) madrs_m[cpu_off[7:2]] <= cpu_wdata;
	end

	// ---- the decoded instruction ----
	typedef struct packed {
		logic [6:0] tra; logic twt; logic [6:0] twa;
		logic xsel; logic [1:0] ysel; logic [5:0] ira; logic iwt; logic [4:0] iwa;
		logic table_; logic mwt; logic mrd; logic ewt; logic [3:0] ewa; logic adrl; logic frcl; logic [1:0] shift;
		logic yrl; logic negb; logic zero; logic bsel;
		logic nofl; logic [5:0] masa; logic adreb; logic nxadr;
	} ins_t;
	function automatic ins_t dec(input logic [63:0] w);
		ins_t i; logic [15:0] w0, w1, w2, w3;
		w0 = w[15:0]; w1 = w[31:16]; w2 = w[47:32]; w3 = w[63:48];
		i.tra = w0[15:9]; i.twt = w0[8]; i.twa = w0[7:1];
		i.xsel = w1[15]; i.ysel = w1[14:13]; i.ira = w1[12:7]; i.iwt = w1[6]; i.iwa = w1[5:1];
		i.table_ = w2[15]; i.mwt = w2[14]; i.mrd = w2[13]; i.ewt = w2[12]; i.ewa = w2[11:8]; i.adrl = w2[7];
		i.frcl = w2[6]; i.shift = w2[5:4]; i.yrl = w2[3]; i.negb = w2[2]; i.zero = w2[1]; i.bsel = w2[0];
		i.nofl = w3[15]; i.masa = w3[14:9]; i.adreb = w3[8]; i.nxadr = w3[7];
		return i;
	endfunction

	ins_t        in;                    // latched at t1
	ins_t        in_c;
	assign in_c = dec(mpro_q);          // valid at t1 (read at t0)
	logic [12:0] coef;
	logic signed [25:0] acc;
	logic signed [23:0] shifted, inputs, yreg;
	logic [12:0] frc;
	logic [11:0] adrs;
	logic [15:0] memval;                // what IWT stores: the latch as copied at the end of the odd step before last
	logic [15:0] latch;                 // the read latch (the DSP's own reads only)
	logic [15:0] cpcopy;                // its copy at the end of the last odd step
	logic [1:0]  nofl_pipe;             // NOFL of steps s-1, s-2

	// ---- read addresses ----
	always_comb begin
		ip_ra = step; cf_ra = step;                         // t0
		ma_ra = in_c.masa;                                  // t1
		tp_ra = 7'(in_c.tra + mdec[6:0]);
		ms_ra = in_c.ira[4:0];
		mixs_sel = in_c.ira[3:0];                         // (mixs_val: the send, a clock later)
		if (!run) begin
			ip_ra = mpro_row; cf_ra = cpu_off[8:2]; ma_ra = cpu_off[7:2];
			tp_ra = cpu_off[9:3]; ms_ra = cpu_off[7:3];
		end
	end

	// ---- t2's datapath ----
	logic signed [23:0] inp_c, x, y, sh_c;
	logic signed [25:0] b;
	logic signed [37:0] prod;
	always_comb begin
		// INPUTS: MEMS, MIXS << 4, EXTS (0), else 0
		if (in.ira <= 6'h1F) inp_c = ms_q;
		else if (in.ira <= 6'h2F) inp_c = {mixs_val, 4'd0};
		else inp_c = 24'sd0;
		// B, or its ones' complement with NEGB (the 1 comes in with the sum at t2: 2026-12-25, room, no negation of
		// its own)
		b = in.zero ? 26'sd0 : in.bsel ? acc : 26'(signed'(tp_q));
		if (in.negb) b = ~b;
		x = in.xsel ? inp_c : tp_q;
		case (in.ysel)
			2'd0: y = 24'($signed(frc));
			2'd1: y = 24'($signed(coef));
			2'd2: y = 24'($signed(yreg[23:11]));
			default: y = {12'd0, yreg[15:4]};
		endcase
		prod = 38'(x) * 38'($signed(y[12:0]));
	end
	// SHIFTED of the previous step's ACC (t1)
	logic signed [26:0] acc2;           // ACC x 2 (27 bits: it must not wrap before the clamp)
	always_comb begin
		acc2 = 27'(acc) <<< 1;
		case (in_c.shift)
			2'd0: sh_c = (acc > 26'sd8388607) ? 24'sd8388607 : (acc < -26'sd8388608) ? -24'sd8388608 : 24'(acc);
			2'd1: sh_c = (acc2 > 27'sd8388607) ? 24'sd8388607 : (acc2 < -27'sd8388608) ? -24'sd8388608 : 24'(acc2);
			2'd2: sh_c = 24'(acc <<< 1);
			default: sh_c = 24'(acc);
		endcase
	end

	// ---- memory: the step's MWT, or its MRD without an MWT (an MRD + MWT reads nothing), at t2 ----
	function automatic logic [19:0] maddr(input logic [15:0] madrs, input ins_t i, input logic [11:0] adrs_r,
	                                      input logic [15:0] md, input logic [15:0] rbpl_r);
		logic [31:0] a; logic [31:0] rbl;
		a = 32'(madrs);
		if (i.adreb) a = a + 32'($signed(adrs_r));
		if (i.nxadr) a = a + 32'd1;
		rbl = (32'd8192 << rbpl_r[14:13]) - 32'd1;
		if (!i.table_) a = (a + 32'(md)) & rbl;
		else a = a & 32'hFFFF;
		return 20'(a + {rbpl_r[11:0], 10'd0});
	endfunction
	wire mem_go = ce && t == 2'd2 && (in.mwt || in.mrd);
	always_ff @(posedge clk) begin
		if (mem_go) begin
			ram_req <= 1'b1;
			ram_we <= in.mwt;
			ram_addr <= maddr(ma_q, in, adrs, mdec, rbpl);
			ram_wdata <= in.nofl ? shifted[23:8] : dsp_pack(shifted);
		end
		if (ram_ack) ram_req <= 1'b0;
		if (rst) ram_req <= 1'b0;
	end

	// ---- buffer writes: the DSP at t3, the CPUs while it is idle ----
	logic cpu_temp, cpu_mems;
	always_comb begin
		cpu_temp = cpu_off[14:10] == 5'b10000;                    // 0x4000-0x43FF
		cpu_mems = cpu_off[14:8] == 7'b1000100;                   // 0x4400-0x44FF
		coef_we  = cpu_en && cpu_we && cpu_off[14:9] == 6'b011000;    // 0x3000-0x31FF
		madrs_we = cpu_en && cpu_we && cpu_off[14:8] == 7'b0110010;   // 0x3200-0x32FF
		mpro_we  = cpu_en && cpu_we && (cpu_off[14:10] == 5'b01101 || cpu_off[14:10] == 5'b01110);   // 0x3400-0x3BFF
		tp_we = 1'b0; tp_wa = 7'(in.twa + mdec[6:0]); tp_wd = shifted; tp_lane = 2'b11;
		ms_we = 1'b0; ms_wa = in.iwa; ms_lane = 2'b11;
		ms_wd = nofl_pipe[1] ? {memval, 8'd0} : dsp_unpack(memval);
		if (ce && t == 2'd3) begin tp_we = in.twt; ms_we = in.iwt; end
		if (cpu_en && cpu_we && cpu_temp) begin
			tp_we = 1'b1; tp_wa = cpu_off[9:3]; tp_wd = {cpu_wdata, cpu_wdata[7:0]};
			tp_lane = cpu_off[2] ? 2'b10 : 2'b01;
		end
		if (cpu_en && cpu_we && cpu_mems && cpu_off[2]) begin      // +0 (bits 7:0) is not CPU-writable
			ms_we = 1'b1; ms_wa = cpu_off[7:3]; ms_wd = {cpu_wdata, 8'd0}; ms_lane = 2'b10;
		end
	end

	// CPU reads (data the clock after the address)
	logic [14:0] roff_q;
	always_ff @(posedge clk) roff_q <= cpu_off;
	always_comb begin
		cpu_rdata = 16'd0;
		if (roff_q[14:9] == 6'b011000) cpu_rdata = {coef_q, 3'd0};
		else if (roff_q[14:8] == 7'b0110010) cpu_rdata = ma_q;
		else if (roff_q[14:10] == 5'b01101 || roff_q[14:10] == 5'b01110) cpu_rdata = mpro_q[roff_q[3:2] * 16 +: 16];
		else if (roff_q[14:10] == 5'b10000) cpu_rdata = roff_q[2] ? tp_q[23:8] : {8'd0, tp_q[7:0]};
		else if (roff_q[14:8] == 7'b1000100) cpu_rdata = roff_q[2] ? ms_q[23:8] : {8'd0, ms_q[7:0]};
		else if (roff_q >= 15'h4580 && roff_q < 15'h45C0) cpu_rdata = ef_cq;
	end

	// EFREG: two copies of 16 words in small memories (the CPUs' read port, the mixer's), cleared after a reset. A
	// step writes one at its t3 (EWT), the CPUs while the DSP is idle.
	logic [15:0] ef_c [16], ef_m [16], ef_cq;
	logic [4:0]  ef_clr;                // clearing: the word (16: done)
	logic        ef_we;
	logic [3:0]  ef_wa;
	logic [15:0] ef_wd;
	always_comb begin
		ef_we = 1'b0; ef_wa = cpu_off[5:2]; ef_wd = cpu_wdata;
		if (!ef_clr[4]) begin ef_we = 1'b1; ef_wa = ef_clr[3:0]; ef_wd = 16'd0; end
		else if (ce && t == 2'd3 && in.ewt) begin ef_we = 1'b1; ef_wa = in.ewa; ef_wd = shifted[23:8]; end
		else if (cpu_en && cpu_we && cpu_off >= 15'h4580 && cpu_off < 15'h45C0) ef_we = 1'b1;
	end
	always_ff @(posedge clk) begin
		if (ef_we) begin ef_c[ef_wa] <= ef_wd; ef_m[ef_wa] <= ef_wd; end
		ef_cq <= ef_c[cpu_off[5:2]];
		ef_rd <= ef_m[ef_ra];
		if (!ef_clr[4]) ef_clr <= ef_clr + 5'd1;
		if (rst) ef_clr <= 5'd0;
	end

	always_ff @(posedge clk) begin
		if (ram_ack && !ram_we) latch <= ram_rdata;
		if (ram_ack) wt <= 1'b0;
		if (mem_go) wt <= 1'b1;
		// a pass that outlasts a sample (its sound RAM steps waiting long for DDR3) delays the next instead of losing it
		if (go && (run || mp_cl)) pend <= 1'b1;
		if ((go || pend) && !run && !mp_cl) begin run <= 1'b1; pend <= 1'b0; step <= 7'd0; t <= 2'd0; end
		if (ce) begin
			t <= t + 2'd1;
			case (t)
				2'd0: if (step[0]) memval <= cpcopy;
				2'd1: begin
					in <= in_c; coef <= coef_q;
					shifted <= sh_c;
				end
				2'd2: begin
					inputs <= inp_c;
					acc <= 26'(prod >>> 12) + b + 26'(in.negb);
					if (in.yrl) yreg <= inp_c;
				end
				default: begin                                         // t3
					if (in.frcl) frc <= (in.shift == 2'd3) ? {1'b0, shifted[11:0]} : shifted[23:11];
					if (in.adrl) adrs <= (in.shift == 2'd3) ? shifted[23:12] : 12'(inputs >>> 16);
					nofl_pipe <= {nofl_pipe[0], in.nofl};
					if (step[0]) cpcopy <= latch;
					step <= step + 7'd1;
					if (step == 7'd127) begin run <= 1'b0; mdec <= mdec - 16'd1; end
				end
			endcase
		end
		if (rst) begin
			run <= 1'b0; wt <= 1'b0; pend <= 1'b0; mdec <= 16'd1; acc <= '0; shifted <= '0; inputs <= '0; frc <= '0; yreg <= '0;
			adrs <= '0; memval <= '0; latch <= '0; cpcopy <= '0; nofl_pipe <= '0; in <= '0; coef <= '0;
		end
	end
endmodule
`default_nettype wire
