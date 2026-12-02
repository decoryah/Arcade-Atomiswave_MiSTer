// aica_wcache.sv: the voices' wave reads, through a cache of 1,024 DDR3 words (8 KB: 256 lines of four words,
// direct-mapped), filled a line at a time by a 4-beat burst, with the next line read ahead: a voice reads sound RAM
// forward, 4 to 16 samples to a word, so the line after the one it reads now is the one it wants next. Up to four line
// reads are in flight at once (at most one to a set); the voices wait only for a line nobody asked for yet (a key-on,
// a loop's start) or one still on its way.
//
// Why: with one-word reads, each a DDR3 round trip queued behind the sound CPU's own (they shared one engine), a pass
// of the voices outlasted a sample in The Rumble Fish 2's demo fight, where the renderer keeps DDR3 busy, and up to a
// third of the samples were left out (the music distorted; the audio build's log, 2026-12-02).
//
// Sound RAM written by anyone (snd_wr, taken off the DDR3 port a clock after the write) empties the word's set; a
// write to a line whose read is in flight (or waits to be issued) leaves that set empty when the read is in, so a voice
// never gets a word older than the last write before its read. A set becomes valid a clock after its last beat is
// written, so a lookup never reads a word in the clock it is written.
//
// The voices' side is aica_vstep's: rd_req held until rd_ack, a byte (rd_byte) or the aligned 16-bit word at rd_addr;
// a hit answers two clocks after the request. The DDR3 side is a read-only master (bursts of 4), m_rvalid's beats in
// the order the reads were taken.
`default_nettype none
module aica_wcache #(
	parameter logic [25:0] SND_BASE = 26'h332_0000
) (
	input  logic        clk,
	input  logic        rst,
	input  logic        w_req,
	input  logic [20:0] w_addr,
	input  logic        w_byte,
	output logic        w_ack,
	output logic [15:0] w_data,
	input  logic        snd_wr,
	input  logic [17:0] snd_wr_word,
	output logic        m_rd,
	output logic [25:0] m_addr,
	input  logic        m_busy,             // the read not taken this clock
	input  logic        m_rvalid,
	input  logic [63:0] m_rdata,
	output logic [1:0]  dbg                 // a debug build's counters: a line read taken, a clock a voice waits
);
	// a line address is sound RAM's byte address bits 20:5: its set (bits 12:5) and tag (bits 20:13)
	(* ramstyle = "M10K, no_rw_check" *) logic [63:0] cd [0:1023];
	(* ramstyle = "M10K, no_rw_check" *) logic [7:0]  ct [0:255];   // a set's tag, for the voices' lookups
	(* ramstyle = "M10K, no_rw_check" *) logic [7:0]  ct2 [0:255];  // the same, for the read-ahead's
	logic [255:0] cv;                       // a set holds its line
	logic [63:0]  cd_q;
	logic [7:0]   ct_q, ct2_q;

	// the reads in flight, oldest first, and the one waiting to be issued
	logic [15:0] fl_a [0:3];                // line address
	logic [3:0]  fl_t;                      // written while in flight
	logic [2:0]  fl_n;                      // entries
	logic [1:0]  fl_b;                      // the oldest one's beats in
	logic        is_v, is_t;                // a read to issue (m_rd), written meanwhile
	logic [15:0] is_a;
	logic        dn_v, dn_ok;               // a line's last beat was written last clock: valid now unless written
	logic [7:0]  dn_s;

	wire  [15:0] w_line = w_addr[20:5];
	wire  [7:0]  wr_set = snd_wr_word[9:2];
	wire  [15:0] wr_line = snd_wr_word[17:2];
	wire         done = m_rvalid && fl_b == 2'd3;
	wire         taken = is_v && !m_busy;

	// the read-ahead: a candidate line, checked two clocks on (its tag read the clock after it is set)
	logic        pf_v, pf_c;
	logic [15:0] pf_a;

	always_ff @(posedge clk)
	begin
		cd_q <= cd[w_addr[12:3]];
		ct_q <= ct[w_addr[12:5]];
		ct2_q <= ct2[pf_a[7:0]];
		if (m_rvalid) cd[{fl_a[0][7:0], fl_b}] <= m_rdata;
		if (done) begin ct[fl_a[0][7:0]] <= fl_a[0][15:8]; ct2[fl_a[0][7:0]] <= fl_a[0][15:8]; end
	end

	// a read in flight, or waiting to be issued, to a line's set
	function automatic logic set_busy(input logic [15:0] a);
		logic h;
		h = is_v && is_a[7:0] == a[7:0];
		for (int k = 0; k < 4; k++) if (3'(k) < fl_n && fl_a[k][7:0] == a[7:0]) h = 1'b1;
		return h;
	endfunction

	typedef enum logic [1:0] { D_IDLE, D_CHK, D_WAIT } dst_t;
	dst_t ds;
	wire  can_issue = !is_v && fl_n < 3'd4;

	assign m_rd = is_v;
	assign m_addr = SND_BASE + {8'd0, is_a, 2'd0};
	assign dbg = {ds != D_IDLE, taken};

	always_ff @(posedge clk)
	begin
		logic        issue_d, issue_p;
		logic [15:0] na;
		logic [15:0] la [0:3];
		logic [3:0]  lt;
		logic [2:0]  ln;
		w_ack <= 1'b0;
		issue_d = 1'b0; issue_p = 1'b0;
		// the voices' lookups
		case (ds)
			D_IDLE: if (w_req && !w_ack) ds <= D_CHK;
			D_CHK:                              // cd_q and ct_q hold the word's entry now
			begin
				if (cv[w_addr[12:5]] && ct_q == w_addr[20:13])
				begin
					logic [15:0] h;
					h = cd_q[16 * w_addr[2:1] +: 16];
					w_data <= w_byte ? {8'd0, w_addr[0] ? h[15:8] : h[7:0]} : h;
					w_ack <= 1'b1;
					ds <= D_IDLE;
				end
				else
				begin
					if (!set_busy(w_line) && can_issue) issue_d = 1'b1;
					ds <= D_WAIT;
				end
				// the next line read ahead (a hit or not)
				pf_v <= 1'b1; pf_c <= 1'b0; pf_a <= w_line + 16'd1;
			end
			default: ds <= D_IDLE;              // D_WAIT: then looked up again
		endcase
		// the read-ahead's check
		if (pf_v && ds != D_CHK)
		begin
			if (!pf_c) pf_c <= 1'b1;
			else
			begin
				pf_v <= 1'b0;
				if (!(cv[pf_a[7:0]] && ct2_q == pf_a[15:8]) && !set_busy(pf_a) && can_issue) issue_p = 1'b1;
			end
		end
		// the reads in flight: the oldest done, the issued one taken, writes marked
		for (int k = 0; k < 4; k++) begin la[k] = fl_a[k]; lt[k] = fl_t[k] || (snd_wr && 3'(k) < fl_n && fl_a[k] == wr_line); end
		ln = fl_n;
		dn_v <= done;
		if (done)
		begin
			dn_s <= la[0][7:0]; dn_ok <= !lt[0];
			for (int k = 0; k < 3; k++) begin la[k] = la[k + 1]; lt[k] = lt[k + 1]; end
			ln = ln - 3'd1;
		end
		if (taken)
		begin
			la[ln[1:0]] = is_a; lt[ln[1:0]] = is_t || (snd_wr && wr_line == is_a);
			ln = ln + 3'd1;
			is_v <= 1'b0;
		end
		for (int k = 0; k < 4; k++) begin fl_a[k] <= la[k]; fl_t[k] <= lt[k]; end
		fl_n <= ln;
		if (m_rvalid) fl_b <= fl_b + 2'd1;
		if (is_v && !taken && snd_wr && wr_line == is_a) is_t <= 1'b1;
		// the sets: valid a clock after the last beat; emptied by a read issued to them, and by a write
		if (dn_v) cv[dn_s] <= dn_ok && !(snd_wr && wr_set == dn_s);
		na = issue_d ? w_line : pf_a;
		if (issue_d || issue_p) begin is_v <= 1'b1; is_a <= na; is_t <= 1'b0; cv[na[7:0]] <= 1'b0; end
		if (snd_wr) cv[wr_set] <= 1'b0;
		if (rst) begin ds <= D_IDLE; cv <= '0; fl_n <= '0; fl_b <= '0; is_v <= 1'b0; pf_v <= 1'b0; dn_v <= 1'b0; end
	end
endmodule
`default_nettype wire
