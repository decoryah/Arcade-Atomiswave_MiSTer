// vram_snap.sv: the renderer's own copy of video memory, as it was when a picture's render was asked for.
//
// The chip draws a picture within milliseconds of STARTRENDER; this core draws it from the next vertical blank on, over
// one or two fields, and the games do not wait: KOF NeoWave writes its fighters' next sprites into video memory (up to
// 600 KB a frame) right after STARTRENDER, and its fighters came out as a mix of two frames' sprites. So the renderer
// reads textures from a second copy of video memory (TEX_BASE in holly_pvr), and this module brings that copy up to
// date only when a render is asked for and no drawing runs: every write beat to video memory, whoever makes it, marks
// its 256-byte block; `req` starts a pass over the marks, each marked block copied from video memory to the copy;
// `busy` holds the picture's first drawing back until the pass is over. A block written during the pass is marked
// again (the mark is cleared before the block is read), so it is copied by the next pass.
`default_nettype none
module vram_snap #(
	parameter logic [25:0] VRAM_BASE = 26'h322_0000,
	parameter logic [25:0] SNAP_BASE = 26'h370_0000
) (
	input  logic        clk,
	input  logic        rst,
	input  logic        w_take,         // a write beat was taken by DDR3 this clock, at word w_word
	input  logic [25:0] w_word,
	input  logic        req,            // a render was asked for (a pulse)
	input  logic        hold,           // a drawing runs: no pass now
	output logic        busy,           // a pass is owed or running
	output logic [23:0] dbg,            // {state, owed, something marked, 3'b0, the block looked at}
	// DDR3 master
	output logic        m_rd,
	output logic        m_we,
	output logic [25:0] m_addr,
	output logic [7:0]  m_burst,
	output logic [63:0] m_wdata,
	output logic [7:0]  m_be,
	input  logic        m_busy,
	input  logic        m_rvalid,
	input  logic [63:0] m_rdata
);
	// the marks: one bit a block of 32 words, 32768 blocks
	(* ramstyle = "M10K, no_rw_check" *) logic mark [0:32767];
	wire  [25:0] w_d = w_word - VRAM_BASE;
	wire         w_hit = w_take && (w_d[25:20] == 6'd0);
	logic        any;                   // something was marked since the last pass began
	logic        owed;

	typedef enum logic [2:0] { S_IDLE, S_SCAN, S_TEST, S_RD, S_RDW, S_WR } st_t;
	st_t         st;
	logic [15:0] idx;                   // the block being looked at (bit 15: past the last)
	logic        mq;
	logic        clr;
	(* ramstyle = "MLAB, no_rw_check" *) logic [63:0] buf_m [0:31];
	logic [5:0]  n;
	logic [63:0] bq;
	// the word the next clock's write beat carries
	wire  [4:0]  b_ra = (st == S_RDW) ? 5'd0 : (st == S_WR && !m_busy) ? n[4:0] + 5'd1 : n[4:0];

	// one write port for the marks: a write's mark first, a pass's clearing waits a clock for it
	always_ff @(posedge clk)
	begin
		if (w_hit) mark[w_d[19:5]] <= 1'b1;
		else if (clr) mark[idx[14:0]] <= 1'b0;
		mq <= mark[idx[14:0]];
	end
	always_ff @(posedge clk)
	begin
		if (m_rvalid && st == S_RDW) buf_m[n[4:0]] <= m_rdata;
		bq <= buf_m[b_ra];
	end

	assign busy = owed || (st != S_IDLE);
	assign dbg = {st, owed, any, 3'd0, idx};
	assign m_rd = (st == S_RD);
	assign m_we = (st == S_WR);
	assign m_addr = ((st == S_WR) ? SNAP_BASE : VRAM_BASE) + {6'd0, idx[14:0], 5'd0};
	assign m_burst = 8'd32;
	assign m_wdata = bq;
	assign m_be = 8'hFF;

	always_ff @(posedge clk)
	begin
		clr <= 1'b0;
		if (req) owed <= 1'b1;
		if (w_hit) any <= 1'b1;
		case (st)
			S_IDLE:
				if (owed && !hold)
				begin
					owed <= req;
					if (any) begin st <= S_SCAN; idx <= 16'd0; any <= w_hit; end
				end
			S_SCAN:                             // the mark of idx is read in this clock
				if (idx[15]) st <= S_IDLE;
				else st <= S_TEST;
			S_TEST:
				if (clr)                        // the mark is being cleared (or the clearing waits for a write's mark)
				begin
					if (w_hit) clr <= 1'b1;
					else st <= S_RD;
				end
				else if (mq) clr <= 1'b1;
				else begin idx <= idx + 16'd1; st <= S_SCAN; end
			S_RD:
				if (!m_busy) begin n <= 6'd0; st <= S_RDW; end
			S_RDW:
				if (m_rvalid)
				begin
					n <= n + 6'd1;
					if (n == 6'd31) begin n <= 6'd0; st <= S_WR; end
				end
			S_WR:
				if (!m_busy)
				begin
					n <= n + 6'd1;
					if (n == 6'd31) begin idx <= idx + 16'd1; st <= S_SCAN; end
				end
			default: st <= S_IDLE;
		endcase
		if (rst) begin st <= S_IDLE; owed <= 1'b0; clr <= 1'b0; any <= 1'b1; end
	end
endmodule
`default_nettype wire
