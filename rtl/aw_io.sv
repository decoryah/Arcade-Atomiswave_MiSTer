// aw_io.sv: the Atomiswave's I/O registers at 0x00600000-0x006007FF (aw_bus dev 3), as Flycast's atomiswave.cpp
// (readMem_A0_006 / writeMem_A0_006) has them:
//   0x280  coins, active low: bits 0-3 players 1-4. The first read after reset returns 0, which makes the BIOS skip its
//          RAM test (Flycast does this). A coin counts as pressed for at most 100 ms after it goes down (Flycast's
//          limit: longer gives coin errors), then not until it is let go.
//   0x284  the device types on Maple buses 2 and 3 (bits 7:4, as the game wrote them)
//   0x288  0 (written and read by every game; unknown)
//   0x28C  the digital outputs (coin counters, lamps): as written; also out on `dout`
// Anything else reads 0xFF. Writes answer at once, reads the next clock.
`default_nettype none
module aw_io #(
	parameter int CLK_HZ = 81_000_000
) (
	input  logic        clk,
	input  logic        rst,
	input  logic        r_req,
	input  logic        r_we,
	input  logic [10:0] r_addr,
	input  logic [31:0] r_wdata,
	output logic        r_ack,
	output logic [31:0] r_rdata,
	input  logic [3:0]  coin,           // 1 = the coin switch is down
	output logic [7:0]  dout
);
	localparam int T100 = CLK_HZ / 10;
	logic        skipped;
	logic [7:0]  devs;
	logic [3:0]  cact;                  // the coin reads as in
	logic [26:0] ct [0:3];
	logic [3:0]  cdone;                 // its 100 ms are over

	always_ff @(posedge clk)
	begin
		for (int s = 0; s < 4; s++)
		begin
			if (!coin[s]) begin ct[s] <= '0; cdone[s] <= 1'b0; end
			else if (!cdone[s])
			begin
				if (ct[s] == 27'(T100)) cdone[s] <= 1'b1;
				else ct[s] <= ct[s] + 27'd1;
			end
			cact[s] <= coin[s] && !cdone[s];
		end
		r_ack <= 1'b0;
		if (r_req)
		begin
			r_ack <= 1'b1;
			if (r_we)
				case (r_addr[10:2])
					9'h0A1: devs <= {r_wdata[7:4], 4'd0};
					9'h0A3: dout <= r_wdata[7:0];
					default: ;
				endcase
			else
				case (r_addr[10:2])
					9'h0A0: begin r_rdata <= skipped ? {28'd0, ~cact} : 32'd0; skipped <= 1'b1; end
					9'h0A1: r_rdata <= {24'd0, devs};
					9'h0A2: r_rdata <= 32'd0;
					9'h0A3: r_rdata <= {24'd0, dout};
					default: r_rdata <= 32'h0000_00FF;
				endcase
		end
		if (rst)
		begin
			skipped <= 1'b0; devs <= '0; dout <= '0; r_ack <= 1'b0;
			for (int s = 0; s < 4; s++) begin ct[s] <= '0; cdone[s] <= 1'b0; end
		end
	end
endmodule
`default_nettype wire
