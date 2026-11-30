// cpu_clk.sv: the SH-4's clock, chosen in the OSD. A PLL of its own (pll/pll_cpu.v: VCO 810 MHz) whose output divider is
// rewritten through MiSTer's PLL reconfiguration block (sys/pll_cfg) while the machine is held in reset: divider 8 is
// 101.25 MHz, 11 is 73.64 (what timing analysis signs off, and the PLL's divider as compiled), 9 is 90, 7 is 115.71.
// Everything above 73.64 MHz runs the CPU faster than the analysis guarantees (docs/core.md); which a board takes is
// found by trying, and the choice is kept per game with the OSD's other settings.
//
// The sequencer runs on the 50 MHz reference: when the machine is held (`hold`) and the choice differs from the divider
// in use, it writes the PLL's mode, its C0 counter and the start, waits for the PLL to lock again and a millisecond more,
// with `busy` up all the while (the machine's reset is kept until it is down). `pclk_num`: the timers' Pphi tick is
// pclk_num / 81 of the CPU's clocks (5 x the divider: 50 MHz of 810 / divider).
`default_nettype none
module cpu_clk (
	input  logic       clk_50,
	input  logic [1:0] sel,         // 0 73.64 (the default), 1 90, 2 101.25, 3 115.71 MHz (any clock: two flip-flops)
	input  logic       hold,        // the machine is held in reset (another clock: through two flip-flops)
	output logic       clk_cpu,
	output logic       busy,        // setting a clock (this clock's)
	output logic [7:0] pclk_num     // (this clock's; it changes only while busy)
);
	function automatic logic [3:0] div_of(input logic [1:0] s);
		case (s)
			2'd0:    return 4'd11;
			2'd1:    return 4'd9;
			2'd2:    return 4'd8;
			default: return 4'd7;
		endcase
	endfunction

	(* altera_attribute = "-name SYNCHRONIZER_IDENTIFICATION FORCED_IF_ASYNCHRONOUS" *) logic [1:0] sel_s1, sel_s2;
	(* altera_attribute = "-name SYNCHRONIZER_IDENTIFICATION FORCED_IF_ASYNCHRONOUS" *) logic hold_s1, hold_s2;
	logic        locked, lk_s1, lk_s2;
	always_ff @(posedge clk_50)
	begin
		sel_s1 <= sel; sel_s2 <= sel_s1;
		hold_s1 <= hold; hold_s2 <= hold_s1;
		lk_s1 <= locked; lk_s2 <= lk_s1;
	end

	wire  [63:0] r2p, p2r;
	pll_cpu u_pll (.refclk(clk_50), .rst(1'b0), .outclk_0(clk_cpu), .locked(locked), .reconfig_to_pll(r2p),
		.reconfig_from_pll(p2r));

	logic        m_reset = 1'b1;
	logic [3:0]  m_rc = 4'd0;
	logic        mw;
	logic [5:0]  ma;
	logic [31:0] md;
	wire         wreq;
	pll_cfg u_cfg (.mgmt_clk(clk_50), .mgmt_reset(m_reset), .mgmt_waitrequest(wreq), .mgmt_read(1'b0), .mgmt_write(mw),
		.mgmt_readdata(), .mgmt_address(ma), .mgmt_writedata(md), .reconfig_to_pll(r2p), .reconfig_from_pll(p2r));

	typedef enum logic [2:0] { S_IDLE, S_MODE, S_DIV, S_GO, S_LOCK } st_t;
	st_t         st = S_IDLE;
	logic [3:0]  cur = 4'd11;           // the divider in use (as compiled)
	logic [3:0]  nxt;
	logic [16:0] settle;
	// the C0 counter's word: counter 0, odd division, no bypass, high and low counts
	wire  [3:0]  hi = (nxt + 4'd1) >> 1;
	wire  [3:0]  lo = nxt >> 1;
	wire  [31:0] c_word = {9'd0, 5'd0, nxt[0], 1'b0, 4'd0, hi, 4'd0, lo};

	assign busy = (st != S_IDLE);
	assign pclk_num = 8'(cur) * 8'd5;
	always_comb
	begin
		mw = 1'b0; ma = 6'd0; md = 32'd0;
		case (st)
			S_MODE: begin mw = 1'b1; ma = 6'h00; md = 32'd0; end    // waitrequest mode
			S_DIV:  begin mw = 1'b1; ma = 6'h05; md = c_word; end   // C counter
			S_GO:   begin mw = 1'b1; ma = 6'h02; md = 32'd0; end    // start (answered once the PLL has locked again)
			default: ;
		endcase
	end
	always_ff @(posedge clk_50)
	begin
		// the reconfiguration block's own reset, at power-on
		if (m_rc != 4'hF) m_rc <= m_rc + 4'd1;
		m_reset <= (m_rc != 4'hF);
		case (st)
			S_IDLE:
				if (!m_reset && hold_s2 && div_of(sel_s2) != cur) begin nxt <= div_of(sel_s2); st <= S_MODE; end
			S_MODE: if (!wreq) st <= S_DIV;
			S_DIV:  if (!wreq) st <= S_GO;
			S_GO:   if (!wreq) begin settle <= '0; st <= S_LOCK; end
			S_LOCK:
				if (!lk_s2) settle <= '0;
				else if (settle[16]) begin cur <= nxt; st <= S_IDLE; end
				else settle <= settle + 17'd1;
			default: st <= S_IDLE;
		endcase
	end
endmodule
`default_nettype wire
