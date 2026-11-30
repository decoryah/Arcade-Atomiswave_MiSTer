// aw2d_wcomb.sv: the list builder's writes to DDR3 gathered into bursts. The list builder writes a word at a time: a
// primitive's record (up to 24 consecutive words, an attribute's two in either order), an entry per tile it touches,
// at the end of a picture 300 headers in a row. Each word was a write of its own, and while the tile core draws (the
// texture unit reading all but continuously) a write waits for the reads in flight to drain: on the board that made
// the CPU's stream to the tile accelerator three times as slow as the list builder (The Rumble Fish's fights, Demolish
// Fist; tb_pvr -ahead). Here the words of one aligned block of eight are collected (in any order); a word for another
// block hands the collected one to the flush stage, which writes it as one burst from its first word to its last, the
// words not written with no byte enables. A full block goes at once if the flush stage is free; `drain` sends what is
// collected (the picture's end), and idle says nothing is left.
`default_nettype none
module aw2d_wcomb #(parameter int AW = 26) (
	input  logic          clk,
	input  logic          rst,
	// the list builder's word
	input  logic          i_valid,
	input  logic [AW-1:0] i_addr,           // in 64-bit words
	input  logic [63:0]   i_data,
	output logic          i_ready,
	input  logic          drain,
	output logic          idle,
	// a master of the DDR3 arbiter
	output logic          m_we,
	output logic [AW-1:0] m_addr,
	output logic [7:0]    m_burst,
	output logic [63:0]   m_wdata,
	output logic [7:0]    m_be,
	input  logic          m_busy
);
	// the block being collected
	logic          cv;
	logic [AW-4:0] cb;
	logic [63:0]   cd [0:7];
	logic [7:0]    cm;
	// the block being written
	logic          fv;
	logic [AW-4:0] fb;
	logic [63:0]   fd [0:7];
	logic [7:0]    fm;
	logic [2:0]    fk, fl;              // the beat being written, the last
	logic          fgo;                 // its first beat is out (a burst under way)

	wire           same = cv && (i_addr[AW-1:3] == cb);
	assign i_ready = !cv || same || !fv;
	wire           take = i_valid && i_ready;
	wire           c_full = cv && (cm == 8'hFF);
	// the collected block moves to the flush stage: a word for another block, a full block, or drain
	wire           move = !fv && cv && ((take && !same) || c_full || drain);
	assign idle = !cv && !fv && !i_valid;

	// the first and last word of a block
	function automatic [2:0] lo8(input [7:0] m);
		lo8 = 3'd7;
		for (int k = 7; k >= 0; k--) if (m[k]) lo8 = 3'(k);
	endfunction
	function automatic [2:0] hi8(input [7:0] m);
		hi8 = 3'd0;
		for (int k = 0; k < 8; k++) if (m[k]) hi8 = 3'(k);
	endfunction

	assign m_we    = fv;
	assign m_addr  = {fb, fk};
	assign m_burst = 8'(fl - fk) + 8'd1;
	assign m_wdata = fd[fk];
	assign m_be    = fm[fk] ? 8'hFF : 8'h00;

	always_ff @(posedge clk) begin
		// the flush stage: a beat a clock as the arbiter takes them (the address and length count only on the first)
		if (fv && !m_busy) begin
			if (fk == fl) fv <= 1'b0;
			fk <= fk + 3'd1;
		end
		if (move) begin
			fv <= 1'b1; fb <= cb; fm <= cm; fk <= lo8(cm); fl <= hi8(cm);
			for (int k = 0; k < 8; k++) fd[k] <= cd[k];
		end
		// collecting
		if (move) cv <= 1'b0;
		if (take) begin
			if (!same) begin
				cv <= 1'b1; cb <= i_addr[AW-1:3];
				cm <= 8'd1 << i_addr[2:0];
			end else cm <= cm | (8'd1 << i_addr[2:0]);
			cd[i_addr[2:0]] <= i_data;
		end
		if (rst) begin cv <= 1'b0; fv <= 1'b0; end
	end
endmodule
`default_nettype wire
