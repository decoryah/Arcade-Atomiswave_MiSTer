// Diagnostic overlay (gaelco3d-mister's g3d_dbg_overlay.sv, the same owner; after gaiapolis-mister's rtl/dbg_overlay.sv): the bottom 8 * ROWS visible lines show ROWS rows of 32 squares
// (16 x 7 pixels), a set bit green, a clear one dark grey, so a hang can be read off the screen. Bit 31 of each row is leftmost.
`default_nettype none
module aw2d_dbg_overlay #(parameter int ROWS = 5) (
	input  logic        clk,
	input  logic        ce_pix,
	input  logic        enable,
	input  logic        de, vsync,
	input  logic [23:0] rgb_in,
	input  logic [32*ROWS-1:0] status, // the top 32 bits row 0 (top) .. [31:0] the last row
	output logic [23:0] rgb_out
);
	logic [3:0] sq;                    // pixel within the square, 0..15
	logic [5:0] col;                   // square within the line
	logic [9:0] y, height;             // visible line; visible lines in the previous frame
	logic       de_d, vs_d;
	always_ff @(posedge clk)
		if (ce_pix)
		begin
			de_d <= de; vs_d <= vsync;
			if (vsync && !vs_d) begin height <= y; y <= 10'd0; end
			else if (de && !de_d) begin sq <= 4'd1; col <= 6'd0; end
			else if (de) begin sq <= sq + 4'd1; if (sq == 4'd15) col <= col + 6'd1; end
			if (!de && de_d) y <= y + 10'd1;
		end

	wire [9:0]  yb = height - y;                                // 1 = the last visible line
	wire        in_band = enable && de && (yb >= 10'd1) && (yb <= 10'(8 * ROWS));
	wire [3:0]  row = 4'((10'(8 * ROWS) - yb) >> 3);
	wire [31:0] word = status[32 * (4'(ROWS - 1) - row) +: 32];
	wire        bitv = word[5'd31 - col[4:0]];
	wire        gap = (sq == 4'd0) || (yb[2:0] == 3'd0) || (col[2:0] == 3'd0 && sq == 4'd1);
	always_comb
		if (in_band && col < 6'd32)
			rgb_out = gap ? 24'h000000 : bitv ? 24'h20e020 : 24'h303030;
		else
			rgb_out = rgb_in;
endmodule
`default_nettype wire
